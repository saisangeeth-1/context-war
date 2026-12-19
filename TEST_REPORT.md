# Test report

## M2 — 2026-12-19

### Offline suite

Environment was Windows with a local `.venv` running Python 3.11.5, FastAPI 0.141.1, Pydantic 2.13.4, HTTPX 0.28.1, Uvicorn 0.52.1, Starlette 1.11.1 and pytest 9.2.0. The existing runtime and dev requirements installed successfully.

| Command | Actual result |
| --- | --- |
| `python -m unittest discover -s tests -v` | 22 passed in 0.126 s |
| `python -m pytest -q` | 22 passed and 3 subtests passed in 0.46 s |
| `python -m pip check` | No broken requirements found |

Starlette emitted one TestClient/HTTPX deprecation warning under pytest. The offline suite used test doubles and mock transports.

### Live verification

The participant confirmed Gemini free-tier access and disabled paid billing. The application's active key matched the entry in the ignored local `.env`. The run made two stateless requests to `gemini-3.5-flash-lite` via Interactions API v1. The minimal probe used `Reply with OK.` with minimal thinking and a 16-token output limit, and returned model text. The local loopback Uvicorn server returned HTTP 200 for `GET /api/health`.

| Request | Gemini HTTP / interaction | Gemini round trip | Local POST round trip | Input | Output | Thought | Total |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Minimal probe | 200 / `completed` | 1,105.9 ms | — | 5 | 2 | 0 | 7 |
| `POST /api/context-war` with `examples/eligible.json` | 200 / `completed` | 789.8 ms | 793.1 ms | 372 | 38 | 0 | 410 |

The local POST returned HTTP 200 with this body:

```json
{"decision":"eligible","evidence":["D1","D3","D5"]}
```

The response had exactly the two required fields, an allowed decision and three unique evidence IDs present in the request. `D1` sets the final policy, `D3` establishes Mira's CGPA and `D5` confirms zero active backlogs. Against the fixture, the verdict earned 40 points and the evidence earned `120 × 3 / (3 + 3) = 60`, for **100/100**. [Official scoring rules](https://www.klymb.ai/hackathons/klymb-vibe-code)

These latencies are individual observations. Live robustness, broader case accuracy and sustained free-tier quota remain unmeasured. The official request field names still need confirmation from starter materials. Frontend, public deployment and independent verification are pending.

## M1 — 2026-12-19

### Actual offline run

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

### Unmeasured at M1

- Live inference availability, project-specific free quota, latency, token use, semantic reasoning, prompt injection resistance, deterministic condition evaluation, evidence sufficiency, minimality and full 30-document case accuracy.
- Plain-model vs enhanced-engine comparison.
- Frontend, public deployment, real judging integration.

Mock tests validate plumbing and output constraints, not reasoning quality. No real API requests were sent.
