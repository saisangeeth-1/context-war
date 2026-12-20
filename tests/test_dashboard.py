import asyncio
import json
import unittest

import httpx
from fastapi.testclient import TestClient

from backend.app.engine import ProofFirstProvider
from backend.app.extraction import Extraction
from backend.app.main import create_app
from backend.app.providers import GeminiProvider, Settings
from backend.app.schemas import DecisionResponse


CASE = {"case_id": "dashboard-test", "question": "Is Isha eligible for Lyra?", "documents": [
    {"id": "P", "text": "Lyra requires a CGPA of at least 7.0."},
    {"id": "A", "text": "Official CGPA: 7.1."}, {"id": "B", "text": "Official CGPA: 6.9."},
]}


class TestBaseline:
    __test__ = False

    async def decide(self, case):
        return DecisionResponse(decision="eligible", evidence=["P", "A"])


class FixtureExtractor:
    async def extract(self, case):
        def source(index):
            return {"document_id": CASE["documents"][index]["id"], "quote": CASE["documents"][index]["text"]}

        return Extraction.model_validate({"student": "Isha", "opportunity": "Lyra", "issues": [],
            "policies": [{"family": "eligibility", "opportunity": "Lyra", "stage": "final", "source": source(0),
                "supersedes": [], "conditions": [{"requirement": {"field": "cgpa", "kind": "number",
                    "op": "gte", "values": ["7.0"], "source": source(0)}, "exceptions": []}]}],
            "facts": [{"student": "Isha", "opportunity": "", "field": "cgpa", "kind": "number", "value": value,
                       "authority": "official", "source": source(index), "supersedes": []}
                      for index, value in ((1, "7.1"), (2, "6.9"))]})


class EmptyExtractor:
    async def extract(self, case):
        return Extraction(student="Isha", opportunity="Lyra", policies=[], facts=[], issues=[])


class DashboardTests(unittest.TestCase):
    def test_dashboard_disconnect_cancels_the_provider_task(self):
        async def exercise():
            started, cancelled = asyncio.Event(), asyncio.Event()
            received = False
            sent = []

            class PendingProvider:
                async def decide(self, case):
                    started.set()
                    try:
                        await asyncio.Future()
                    finally:
                        cancelled.set()

            async def receive():
                nonlocal received
                if not received:
                    received = True
                    return {"type": "http.request", "body": json.dumps({"case": CASE}).encode(), "more_body": False}
                await started.wait()
                return {"type": "http.disconnect"}

            async def send(message):
                sent.append(message)

            app = create_app(TestBaseline(), dashboard_factory=lambda *_: PendingProvider())
            scope = {"type": "http", "method": "POST", "path": "/api/dashboard/analysis", "query_string": b"",
                     "headers": [(b"content-type", b"application/json")], "scheme": "http",
                     "server": ("testserver", 80), "client": ("testclient", 1)}
            await asyncio.wait_for(app(scope, receive, send), timeout=2)
            self.assertTrue(cancelled.is_set())
            self.assertEqual(sent[0]["status"], 499)

        asyncio.run(exercise())

    def test_samples_are_labelled_and_judging_route_is_still_exact(self):
        baseline = TestBaseline()
        with TestClient(create_app(baseline, dashboard_factory=lambda *_: baseline)) as client:
            samples = client.get("/api/dashboard/samples").json()
            self.assertEqual(len(samples), 5)
            self.assertTrue(all(len(sample["packet"]["documents"]) == 30 and sample["accepted_evidence"] for sample in samples))
            dashboard = client.post("/api/dashboard/analysis", json={"case": CASE}).json()
            judging = client.post("/api/context-war", json=CASE).json()
        self.assertEqual(judging, {"case_id": CASE["case_id"], "decision": "eligible", "evidence": ["P", "A"]})
        self.assertEqual(dashboard["result"], {"decision": "eligible", "evidence": ["P", "A"]})
        self.assertTrue(dashboard["schema_validated"])
        self.assertFalse(dashboard["deterministic_verification"])
        self.assertEqual(dashboard["engine_used"], "baseline")
        self.assertGreaterEqual(dashboard["latency_ms"], 0)
        self.assertEqual(dashboard["conditions"], [])

    def test_proof_summary_and_conflict_come_from_verifier(self):
        engine = ProofFirstProvider(FixtureExtractor())
        with TestClient(create_app(TestBaseline(), dashboard_factory=lambda *_: engine)) as client:
            response = client.post("/api/dashboard/analysis", json={"case": CASE, "engine": "proof_first"})
        self.assertEqual(response.status_code, 200)
        details = response.json()
        self.assertTrue(details["deterministic_verification"])
        self.assertEqual(details["result"], {"decision": "insufficient_info", "evidence": ["A", "B", "P"]})
        self.assertEqual(details["conditions"][0]["source"], {"document_id": "P", "quote": CASE["documents"][0]["text"]})
        self.assertEqual(details["conflicts"][0]["evidence"], ["A", "B", "P"])

    def test_fallback_is_disclosed_without_verified_details(self):
        engine = ProofFirstProvider(EmptyExtractor(), TestBaseline())
        with TestClient(create_app(TestBaseline(), dashboard_factory=lambda *_: engine)) as client:
            details = client.post("/api/dashboard/analysis", json={"case": CASE, "engine": "proof_first"}).json()
        self.assertEqual(details["requested_engine"], "proof_first")
        self.assertEqual(details["engine_used"], "baseline")
        self.assertEqual(details["fallback_reason"], "unsupported_proof")
        self.assertFalse(details["deterministic_verification"])
        self.assertEqual(details["conflicts"], [])

    def test_quota_provider_and_packet_errors_are_sanitized(self):
        for upstream, dashboard, code in ((429, 429, "quota_exhausted"), (503, 503, "provider_unavailable")):
            with self.subTest(upstream=upstream):
                def factory(mode, observe):
                    transport = httpx.MockTransport(lambda _: httpx.Response(upstream, text="private provider payload"))
                    return GeminiProvider(Settings("unit-test-key", "gemini-3.5-flash-lite", 2), transport, observe)
                with TestClient(create_app(TestBaseline(), dashboard_factory=factory)) as client:
                    response = client.post("/api/dashboard/analysis", json={"case": CASE})
                    invalid = client.post("/api/dashboard/analysis", json={"case": CASE, "engine": "private-input"})
                self.assertEqual(response.status_code, dashboard)
                self.assertEqual(response.json(), {"detail": {"code": code}})
                self.assertEqual(invalid.status_code, 422)
                self.assertEqual(invalid.json(), {"detail": {"code": "invalid_packet"}})
