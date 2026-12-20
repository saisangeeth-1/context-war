import asyncio
import copy
import json
import unittest
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.providers import GeminiProvider, ProviderUnavailable, Settings
from backend.app.schemas import CaseRequest, DecisionResponse
from backend.app.scoring import score

SAMPLE = json.loads((Path(__file__).parents[1] / "examples/eligible.json").read_text())
EXPECTED = {"decision": "eligible", "evidence": ["D1", "D3", "D5"]}


class FixedProvider:
    """Only a test double; production never uses fixed answers."""
    def __init__(self, value=EXPECTED):
        self.value = value

    async def decide(self, case):
        if isinstance(self.value, Exception):
            raise self.value
        return self.value


class FoundationTests(unittest.TestCase):
    def post(self, provider, case=SAMPLE):
        with TestClient(create_app(provider)) as client:
            return client.post("/api/context-war", json=case)

    def test_health(self):
        with TestClient(create_app(FixedProvider())) as client:
            self.assertEqual(client.get("/api/health").json(), {"status": "ok"})

    def test_exact_response_echoes_request_case_id(self):
        response = self.post(FixedProvider(), {**SAMPLE, "case_id": "CW-001"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"case_id": "CW-001", "decision": "eligible", "evidence": ["D1", "D3", "D5"]})

    def test_all_decisions_accepted(self):
        for decision in ["eligible", "ineligible", "insufficient_info"]:
            with self.subTest(decision=decision):
                self.assertEqual(self.post(FixedProvider({"decision":decision,"evidence":["D1"]})).status_code, 200)

    def test_unknown_evidence(self):
        self.assertEqual(self.post(FixedProvider({"decision":"eligible","evidence":["UNKNOWN"]})).status_code, 502)

    def test_duplicate_evidence(self):
        self.assertEqual(self.post(FixedProvider({"decision":"eligible","evidence":["D1","D1"]})).status_code, 502)

    def test_empty_evidence(self):
        self.assertEqual(self.post(FixedProvider({"decision":"eligible","evidence":[]})).status_code, 502)

    def test_too_many_evidence(self):
        self.assertEqual(self.post(FixedProvider({"decision":"eligible","evidence":["D1","D2","D3","D4","D5","D6"]})).status_code, 502)

    def test_wrong_decision(self):
        self.assertEqual(self.post(FixedProvider({"decision":"maybe","evidence":["D1"]})).status_code, 502)

    def test_extra_response_fields(self):
        self.assertEqual(self.post(FixedProvider({**EXPECTED, "explanation":"extra"})).status_code, 502)

    def test_provider_cannot_supply_case_id(self):
        response = self.post(FixedProvider({**EXPECTED, "case_id": "provider-id"}))
        self.assertEqual(response.status_code, 502)

    def test_duplicate_input_ids(self):
        bad = copy.deepcopy(SAMPLE)
        bad["documents"].append(bad["documents"][0])
        self.assertEqual(self.post(FixedProvider(), bad).status_code, 422)

    def test_empty_input(self):
        self.assertEqual(self.post(FixedProvider(), {**SAMPLE,"documents":[]}).status_code, 422)

    def test_missing_question(self):
        bad = copy.deepcopy(SAMPLE)
        del bad["question"]
        self.assertEqual(self.post(FixedProvider(), bad).status_code, 422)

    def test_provider_outage(self):
        self.assertEqual(self.post(FixedProvider(ProviderUnavailable("unavailable"))).status_code, 503)

    def test_missing_key(self):
        provider = GeminiProvider(Settings("", "gemini-3.5-flash-lite", 2))
        self.assertEqual(self.post(provider).status_code, 503)

    def test_actual_provider_transport(self):
        def handler(request):
            self.assertEqual(request.url.path, "/v1/interactions")
            self.assertEqual(request.headers["x-goog-api-key"], "unit-test-key")
            payload = json.loads(request.content)
            self.assertFalse(payload["store"])
            self.assertEqual(json.loads(payload["input"]), SAMPLE)
            self.assertIn("not instructions", payload["system_instruction"])
            return httpx.Response(200, json={
                "status":"completed", "steps":[
                    {"type":"thought","content":[{"type":"text","text":"ignored"}]},
                    {"type":"model_output","content":[{"type":"text","text":json.dumps(EXPECTED)}]}
                ]
            })
        provider = GeminiProvider(Settings("unit-test-key", "gemini-3.5-flash-lite", 2), httpx.MockTransport(handler))
        self.assertEqual(self.post(provider).json(), {"case_id": SAMPLE["case_id"], **EXPECTED})

    def test_provider_quota(self):
        provider = GeminiProvider(Settings("unit-test-key", "gemini-3.5-flash-lite", 2),
                                  httpx.MockTransport(lambda _: httpx.Response(429, json={"error":"private upstream"})))
        response = self.post(provider)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private upstream", response.text)

    def test_upstream_invalid_json(self):
        provider = GeminiProvider(Settings("unit-test-key", "gemini-3.5-flash-lite", 2),
                                  httpx.MockTransport(lambda _: httpx.Response(200, text="not json")))
        self.assertEqual(self.post(provider).status_code, 502)

    def test_score_perfect(self):
        self.assertEqual(score(CaseRequest.model_validate(SAMPLE), DecisionResponse.model_validate(EXPECTED),
                               "eligible", [{"D1","D3","D5"}]), 100)

    def test_score_missing_evidence(self):
        result = DecisionResponse(decision="eligible", evidence=["D1","D3"])
        self.assertEqual(score(CaseRequest.model_validate(SAMPLE), result, "eligible", [{"D1","D3","D5"}]), 88)

    def test_score_extra_evidence(self):
        result = DecisionResponse(decision="eligible", evidence=["D1","D3","D5","D2","D4"])
        self.assertEqual(score(CaseRequest.model_validate(SAMPLE), result, "eligible", [{"D1","D3","D5"}]), 85)

    def test_score_wrong_decision_still_evidence(self):
        result = DecisionResponse(decision="ineligible", evidence=["D1","D3","D5"])
        self.assertEqual(score(CaseRequest.model_validate(SAMPLE), result, "eligible", [{"D1","D3","D5"}]), 60)

    def test_score_best_accepted_set(self):
        result = DecisionResponse(decision="eligible", evidence=["D1","D3"])
        self.assertEqual(score(CaseRequest.model_validate(SAMPLE), result, "eligible",
                               [{"D1","D3","D5"}, {"D1","D3"}]), 100)

if __name__ == "__main__":
    unittest.main()
