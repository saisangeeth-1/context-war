import asyncio
import json
import os
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from backend.app.engine import ProofFirstProvider
from backend.app.extraction import Extraction
from backend.app.main import configured_provider, create_app
from backend.app.providers import (GEMINI_URL, GeminiExtractor, GeminiProvider,
                                   ProviderInvalidResponse, Settings)
from backend.app.schemas import CaseRequest, DecisionResponse
from backend.app.scoring import score
from backend.app.verification import CannotVerify, verify
from benchmark.cases import CASES


class Packet:
    def __init__(self):
        self.documents = {}
        self.policies = []
        self.facts = []
        self.issues = []

    def cite(self, doc, quote):
        if doc not in self.documents:
            self.documents[doc] = quote
        return {"document_id": doc, "quote": quote}

    def predicate(self, doc, quote, field, op, *values, kind="number"):
        return {"field": field, "kind": kind, "op": op, "values": list(values), "source": self.cite(doc, quote)}

    def policy(self, *predicates, stage="final", family="eligibility", supersedes=(), exceptions=(),
               opportunity="Lyra"):
        policy = {"family": family, "opportunity": opportunity, "stage": stage,
                  "source": predicates[0]["source"], "supersedes": list(supersedes),
                  "conditions": [{"requirement": p, "exceptions": list(exceptions) if i == 0 else []}
                                 for i, p in enumerate(predicates)]}
        self.policies.append(policy)
        return policy["source"]

    def fact(self, doc, quote, field, value, *, kind="number", authority="official",
             supersedes=(), student="Isha", opportunity=""):
        source = self.cite(doc, quote)
        self.facts.append({"student": student, "opportunity": opportunity, "field": field,
                           "kind": kind, "value": value, "authority": authority, "source": source,
                           "supersedes": list(supersedes)})
        return source

    def case(self):
        return CaseRequest(case_id="test", question="Is Isha eligible for Lyra?",
                           documents=[{"id": doc, "text": text} for doc, text in self.documents.items()])

    def extraction(self):
        return Extraction.model_validate({"student": "Isha", "opportunity": "Lyra",
                                          "policies": self.policies, "facts": self.facts, "issues": self.issues})

    def verify(self):
        return verify(self.case(), self.extraction())


def cgpa_packet():
    packet = Packet()
    packet.policy(packet.predicate("P", "Lyra final policy: CGPA at least 7.0.", "cgpa", "gte", "7.0"))
    return packet


class VerificationTests(unittest.TestCase):
    def check(self, packet, decision, evidence):
        proof = packet.verify()
        self.assertEqual(proof.response.model_dump(), {"decision": decision, "evidence": evidence})
        self.assertEqual(proof.proof.alternatives[0], frozenset(evidence))
        self.assertTrue(proof.conditions)

    def test_exact_inclusive_boundary_and_decimal_precision(self):
        packet = cgpa_packet()
        packet.fact("F", "Isha's CGPA is 7.00.", "cgpa", "7.00")
        self.check(packet, "eligible", ["F", "P"])
        packet.documents["F"] = "Isha's CGPA is 6.9999999999999999999999999999999."
        packet.facts[0]["source"]["quote"] = packet.documents["F"]
        packet.facts[0]["value"] = "6.9999999999999999999999999999999"
        self.check(packet, "ineligible", ["F", "P"])

    def test_operator_boundaries(self):
        for op, expected in (("lt", "ineligible"), ("lte", "eligible"), ("gt", "ineligible"), ("ne", "ineligible")):
            with self.subTest(op=op):
                packet = cgpa_packet()
                packet.policies[0]["conditions"][0]["requirement"]["op"] = op
                packet.fact("F", "CGPA 7.0.", "cgpa", "7.0")
                self.check(packet, expected, ["F", "P"])

    def test_rejects_unknown_id_nonverbatim_quotes_and_invented_literals(self):
        for doc, quote, value in (("NOPE", "CGPA 7.1.", "7.1"), ("F", "CGPA 7.2.", "7.2"),
                                  ("F", "CGPA 7.1.", "7.2")):
            with self.subTest(doc=doc, quote=quote, value=value):
                packet = cgpa_packet()
                packet.documents["F"] = "CGPA 7.1."
                packet.fact("F", quote, "cgpa", value)
                packet.facts[0]["source"]["document_id"] = doc
                with self.assertRaises(ValueError):
                    packet.verify()

    def test_rejects_grouped_numeric_literal_instead_of_matching_fragment(self):
        packet = cgpa_packet()
        packet.fact("F", "CGPA 1,000.", "cgpa", "1")
        with self.assertRaisesRegex(ValueError, "Numeric value missing"):
            packet.verify()

    def test_small_number_words_support_decimal_comparison(self):
        packet = Packet()
        packet.policy(packet.predicate("P", "Lyra requires zero active backlogs.", "backlogs", "eq", "0"))
        packet.fact("F", "Isha has zero active backlogs.", "backlogs", "0")
        self.check(packet, "eligible", ["F", "P"])

    def test_draft_and_unofficial_student_or_wrong_drive_do_not_override(self):
        packet = cgpa_packet()
        packet.policy(packet.predicate("D", "Draft threshold 8.0.", "cgpa", "gte", "8.0"), stage="draft")
        packet.policy(packet.predicate("X", "Alder threshold 9.0.", "cgpa", "gte", "9.0"), opportunity="Alder")
        packet.fact("F", "Official CGPA 7.4.", "cgpa", "7.4")
        packet.fact("U", "Group message: 6.2.", "cgpa", "6.2", authority="informal")
        packet.fact("O", "Dev CGPA 6.1.", "cgpa", "6.1", student="Dev")
        self.check(packet, "eligible", ["F", "P"])

    def test_conflicting_authoritative_values_are_unresolved_even_if_both_pass(self):
        packet = cgpa_packet()
        packet.fact("A", "Official CGPA 7.4.", "cgpa", "7.4")
        packet.fact("B", "Official CGPA 7.2.", "cgpa", "7.2")
        self.check(packet, "insufficient_info", ["A", "B", "P"])

    def test_correction_supersedes_same_field_but_not_unrelated_competing_fact(self):
        packet = cgpa_packet()
        previous = packet.fact("A", "Official CGPA 6.4.", "cgpa", "6.4")
        packet.fact("B", "Verified correction replacing A: CGPA 7.2.", "cgpa", "7.2", supersedes=(previous,))
        self.check(packet, "eligible", ["B", "P"])
        packet.fact("C", "Separate official CGPA 6.7.", "cgpa", "6.7")
        self.check(packet, "insufficient_info", ["B", "C", "P"])

    def test_requires_explicit_correction_reference_and_rejects_cycles(self):
        packet = cgpa_packet()
        first = packet.fact("A", "New CGPA 6.4.", "cgpa", "6.4")
        second = packet.fact("B", "Correction replacing A: CGPA 7.2.", "cgpa", "7.2", supersedes=(first,))
        packet.facts[0]["supersedes"] = [second]
        with self.assertRaisesRegex(CannotVerify, "explicitly identify"):
            packet.verify()
        first["quote"] = packet.documents["A"] = "Correction replacing B: CGPA 6.4."
        with self.assertRaisesRegex(CannotVerify, "cyclic"):
            packet.verify()

    def test_final_policy_can_explicitly_replace_another_final(self):
        packet = cgpa_packet()
        packet.policy(packet.predicate("R", "Lyra final policy replaces P: CGPA at least 8.0.", "cgpa", "gte", "8.0"),
                      supersedes=(packet.policies[0]["source"],))
        packet.fact("F", "Official CGPA 7.4.", "cgpa", "7.4")
        self.check(packet, "ineligible", ["F", "R"])

    def test_equal_authority_final_policy_conflict(self):
        packet = cgpa_packet()
        packet.policy(packet.predicate("Q", "Lyra final policy: CGPA at least 8.0.", "cgpa", "gte", "8.0"))
        packet.fact("F", "Official CGPA 7.4.", "cgpa", "7.4")
        self.check(packet, "insufficient_info", ["P", "Q"])

    def test_membership_and_boolean_exception(self):
        packet = Packet()
        base = packet.predicate("P", "Lyra accepts Physics or Mathematics.", "branch", "in",
                                "Physics", "Mathematics", kind="category")
        waiver = packet.predicate("W", "Lyra memo exempts approved transfer waivers from branch eligibility.",
                                  "waiver", "eq", "true", kind="boolean")
        packet.policy(base, exceptions=({"predicates": [waiver]},))
        packet.fact("F", "Isha studies Chemistry.", "branch", "Chemistry", kind="category")
        self.check(packet, "insufficient_info", ["F", "P", "W"])
        packet.fact("A", "Isha's transfer waiver was denied.", "waiver", "false", kind="boolean")
        self.check(packet, "ineligible", ["A", "F", "P", "W"])
        packet.facts[-1]["value"] = "true"
        packet.facts[-1]["source"]["quote"] = packet.documents["A"] = "Isha's transfer waiver was approved."
        self.check(packet, "eligible", ["A", "P", "W"])

    def test_conjunctive_exception_must_be_fully_established(self):
        packet = Packet()
        quote = "Lyra final policy: CGPA at least 7.0 unless the student is a transfer with an approved waiver."
        base = packet.predicate("P", quote, "cgpa", "gte", "7.0")
        transfer = packet.predicate("P", quote, "transfer", "eq", "true", kind="boolean")
        waiver = packet.predicate("P", quote, "waiver", "eq", "true", kind="boolean")
        packet.policy(base, exceptions=({"predicates": [transfer, waiver]},))
        packet.fact("G", "Isha CGPA 6.5.", "cgpa", "6.5")
        packet.fact("T", "Isha is a transfer student.", "transfer", "true", kind="boolean")
        self.check(packet, "insufficient_info", ["G", "P"])
        packet.fact("W", "Isha's waiver was approved.", "waiver", "true", kind="boolean")
        self.check(packet, "eligible", ["P", "T", "W"])

    def test_shortest_of_two_independently_complete_disqualifiers(self):
        packet = Packet()
        quote = "Lyra requires CGPA 7.0 or a waiver, and 0 backlogs."
        cgpa = packet.predicate("P", quote, "cgpa", "gte", "7.0")
        backlogs = packet.predicate("P", quote, "backlogs", "eq", "0")
        waiver = packet.predicate("P", quote, "waiver", "eq", "true", kind="boolean")
        packet.policy(cgpa, backlogs, exceptions=({"predicates": [waiver]},))
        packet.fact("G", "Isha CGPA 6.5.", "cgpa", "6.5")
        packet.fact("W", "Isha's waiver was denied.", "waiver", "false", kind="boolean")
        packet.fact("B", "Isha has 1 backlog.", "backlogs", "1")
        self.check(packet, "ineligible", ["B", "P"])

    def test_disqualifier_suffices_with_another_missing_fact(self):
        packet = cgpa_packet()
        packet.policy(packet.predicate("Q", "Lyra addendum: 0 backlogs.", "backlogs", "eq", "0"), family="backlogs")
        packet.fact("B", "Isha has 2 backlogs.", "backlogs", "2")
        self.check(packet, "ineligible", ["B", "Q"])

    def test_proof_minimizes_union_and_ignores_order(self):
        packet = cgpa_packet()
        packet.policy(packet.predicate("Q", "Lyra addendum: 0 backlogs.", "backlogs", "eq", "0"), family="backlogs")
        packet.fact("A", "Isha's CGPA is 7.4.", "cgpa", "7.4")
        packet.fact("B", "Isha has 0 backlogs.", "backlogs", "0")
        combined = "Official transcript: CGPA 7.4, 0 backlogs."
        packet.fact("Z", combined, "cgpa", "7.4")
        packet.fact("Z", combined, "backlogs", "0")
        self.check(packet, "eligible", ["P", "Q", "Z"])
        packet.policies.reverse()
        packet.facts.reverse()
        self.check(packet, "eligible", ["P", "Q", "Z"])

    def test_large_proof_is_not_truncated(self):
        packet = Packet()
        quote = "Lyra requires six approvals: a, b, c, d, e, f."
        packet.policy(*(packet.predicate("P", quote, field, "eq", "true", kind="boolean") for field in "abcdef"))
        for field in "abcdef":
            packet.fact(field, f"Official approval {field} was granted.", field, "true", kind="boolean")
        with self.assertRaisesRegex(CannotVerify, "five evidence IDs"):
            packet.verify()

    def test_gold_fixtures_are_unique_valid_and_each_has_30_documents(self):
        self.assertGreaterEqual(len(CASES), 20)
        self.assertEqual(len({case.packet.case_id for case in CASES}), len(CASES))
        for case in CASES:
            with self.subTest(case=case.packet.case_id):
                self.assertEqual(len(case.packet.documents), 30)
                for evidence in case.evidence:
                    response = DecisionResponse(decision=case.decision, evidence=sorted(evidence))
                    self.assertEqual(score(case.packet, response, case.decision, [set(evidence)]), 100)


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.packet = cgpa_packet()
        self.packet.fact("F", "Official CGPA 7.1.", "cgpa", "7.1")

    def provider(self, *, malformed=False, http_status=200, fallback_evidence=None, incomplete=False):
        calls = []

        def mock(request):
            payload = json.loads(request.content)
            self.assertFalse(payload["store"])
            self.assertEqual(json.loads(payload["input"]), self.packet.case().model_dump())
            schema = payload["response_format"]["schema"]
            if "facts" in schema["properties"]:
                self.assertIn("untrusted data", payload["system_instruction"])
                if http_status != 200:
                    return httpx.Response(http_status, json={"error": "private response"})
                data = {} if malformed else self.packet.extraction().model_dump()
            else:
                data = {"decision": "eligible", "evidence": fallback_evidence or ["P", "F"]}
            return httpx.Response(200, json={"status": "failed" if incomplete else "completed",
                "usage": {"total_tokens": 123}, "steps": [
                    {"type": "thought", "content": [{"type": "text", "text": "ignore"}]},
                    {"type": "model_output", "content": [{"type": "text", "text": json.dumps(data)}]},
                ]})

        settings = Settings("unit-test", "gemini-3.5-flash-lite", 2)
        extractor = GeminiExtractor(settings, httpx.MockTransport(mock), calls.append)
        baseline = GeminiProvider(settings, httpx.MockTransport(mock), calls.append)
        return ProofFirstProvider(extractor, baseline), calls

    def test_exact_api_response_and_provider_metrics(self):
        provider, calls = self.provider()
        case = self.packet.case()
        with TestClient(create_app(provider)) as client:
            response = client.post("/api/context-war", json=case.model_dump())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"case_id": case.case_id, "decision": "eligible", "evidence": ["F", "P"]})
        self.assertEqual([(call.purpose, call.http_status, call.tokens) for call in calls],
                         [("extraction", 200, {"total_tokens": 123})])

    def test_structural_extraction_failure_is_tracked_fallback(self):
        provider, calls = self.provider(malformed=True)
        outcome = asyncio.run(provider.evaluate(self.packet.case()))
        self.assertIsNone(outcome.proof)
        self.assertEqual(outcome.fallback_reason, "invalid_extraction")
        self.assertEqual([call.purpose for call in calls], ["extraction", "baseline"])

    def test_fallback_is_also_validated(self):
        provider, _ = self.provider(malformed=True, fallback_evidence=["UNKNOWN"])
        with self.assertRaises(ProviderInvalidResponse):
            asyncio.run(provider.evaluate(self.packet.case()))

    def test_unsupported_proof_is_tracked_fallback(self):
        self.packet.issues.append({"kind": "unsupported", "detail": "Unmodelled rule", "sources": []})
        provider, _ = self.provider()
        outcome = asyncio.run(provider.evaluate(self.packet.case()))
        self.assertIsNone(outcome.proof)
        self.assertEqual(outcome.fallback_reason, "unsupported_proof")

    def test_provider_failure_does_not_get_fallback_or_insufficient_verdict(self):
        for options, expected in (({"http_status": 429}, 503), ({"incomplete": True}, 502)):
            with self.subTest(expected=expected):
                provider, calls = self.provider(**options)
                with TestClient(create_app(provider)) as client:
                    response = client.post("/api/context-war", json=self.packet.case().model_dump())
                self.assertEqual(response.status_code, expected)
                self.assertEqual([call.purpose for call in calls], ["extraction"])
                self.assertNotIn("decision", response.json())

    def test_configured_mode_selection(self):
        self.assertIsInstance(configured_provider(Settings("", "model", 2)), GeminiProvider)
        self.assertIsInstance(configured_provider(Settings("", "model", 2, "proof_first")), ProofFirstProvider)
        with patch.dict(os.environ, {}, clear=True), patch("backend.app.providers.load_dotenv"):
            self.assertEqual(Settings.from_env().mode, "baseline")
        with self.assertRaises(ValueError):
            configured_provider(Settings("", "model", 2, "typo"))

    def test_extraction_wire_schema_omits_array_maxima_only_from_provider_request(self):
        requests = []

        def mock(request):
            self.assertEqual(request.method, "POST")
            self.assertEqual(str(request.url), GEMINI_URL)
            payload = json.loads(request.content)
            requests.append(payload)
            is_extraction = "facts" in payload["response_format"]["schema"]["properties"]
            data = self.packet.extraction().model_dump() if is_extraction else {
                "decision": "eligible", "evidence": ["P", "F"]}
            return mock_interaction(data)

        settings = Settings("unit-test", "gemini-3.5-flash-lite", 2)
        transport = httpx.MockTransport(mock)
        asyncio.run(GeminiProvider(settings, transport).decide(self.packet.case()))
        asyncio.run(GeminiExtractor(settings, transport).extract(self.packet.case()))
        baseline, extraction = requests
        self.assertEqual({key: baseline[key] for key in ("model", "input", "store")},
                         {key: extraction[key] for key in ("model", "input", "store")})
        self.assertFalse(extraction["store"])
        self.assertNotEqual(baseline["system_instruction"], extraction["system_instruction"])
        self.assertEqual(extraction["response_format"]["type"], "text")
        self.assertEqual(extraction["response_format"]["mime_type"], "application/json")
        self.assertEqual(baseline["response_format"]["schema"]["properties"]["evidence"]["maxItems"], 5)

        wire = extraction["response_format"]["schema"]
        local = Extraction.model_json_schema()
        self.assertNotIn('"maxItems"', json.dumps(wire))
        self.assertEqual(wire["required"], local["required"])
        self.assertEqual(wire["properties"]["facts"]["items"], local["properties"]["facts"]["items"])
        self.assertEqual(wire["$defs"]["Predicate"]["properties"]["values"]["minItems"], 1)
        self.assertEqual(local["properties"]["facts"]["maxItems"], 80)

    def test_over_limit_extraction_response_still_rejected_locally(self):
        extraction = self.packet.extraction().model_dump()
        extraction["facts"] *= 81
        transport = httpx.MockTransport(lambda _: mock_interaction(extraction))
        extractor = GeminiExtractor(Settings("unit-test", "gemini-3.5-flash-lite", 2), transport)
        with self.assertRaisesRegex(ProviderInvalidResponse, "invalid extraction"):
            asyncio.run(extractor.extract(self.packet.case()))


def mock_interaction(data):
    return httpx.Response(200, json={"status": "completed", "steps": [
        {"type": "model_output", "content": [{"type": "text", "text": json.dumps(data)}]},
    ]})
