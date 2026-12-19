# Test report — M1 / 2026-12-19

## Actual offline run

Command: `python -m unittest discover -s tests -v`

Environment: Python 3.12.16, FastAPI 0.141.1, Pydantic 2.13.4, HTTPX 0.28.1.

**22 tests passed; 0 failed** (0.146 s of unittest runtime).

| Area | Tested behavior |
| --- | --- |
| HTTP contract | Liveness, exact two-field successful body, all three permitted decisions |
| Evidence validation | Unknown ID, duplicate IDs, zero IDs, >5 IDs, forbidden extra field |
| Request validation | Duplicate input IDs, empty records, missing question |
| Model failures | Missing key, simulated provider outage, 429 quota response, malformed upstream JSON |
| Gemini adapter | Mock transport verifies request path, complete packet, stateless flag, system instruction; parses model output |
| Scoring | 100-point perfect answer, 88-point partial evidence, 85-point excess evidence, 60-point wrong-decision/correct-evidence case, best matching accepted set |

Invalid verdicts also rejected. The request field names are provisional pending actual starter packet.
A deprecation warning appeared from Starlette TestClient's use of HTTPX; no test failure.

## Not yet measured

- Live inference availability, project-specific free quota, latency, token use, semantic reasoning, prompt injection resistance, deterministic condition evaluation, evidence sufficiency, minimality and full 30-document case accuracy.
- Plain-model vs enhanced-engine comparison.
- Frontend, public deployment, real judging integration.

Mock tests validate plumbing and output constraints, not reasoning quality. No real API requests were sent.
