# Test report

## M6 — 2026-12-20

Started from `3dab9b2` and published the full `main` history. Before the first push, the secret audit checked 45 workspace files and all reachable Git ref and reflog objects, including eight commits and 75 blobs. It found zero matches for the configured Gemini key, common provider tokens, private keys, credential-bearing URLs or prohibited filenames. The post-deployment audit also found zero matches across the deployed history and working documentation. The uploaded Vercel archives came from Git commits and excluded local credentials. `GEMINI_API_KEY` is a sensitive server-side Production variable on a verified Hobby project. The configured key was absent from the public HTML and its JavaScript and CSS assets.

| Local regression | Actual result |
| --- | --- |
| Backend `unittest` and pytest | 53 passed in each runner, with 38 pytest subtests passed |
| `pip check` | No broken requirements |
| Frontend Vitest | 5 passed |
| Chromium integration | 5 passed, using offline analysis fixtures |
| TypeScript and Vite production build | Passed |

The first cloud build returned HTTP 404 and had no app output. Setting `framework` to `fastapi` explicitly and running the Vite build resolved that packaging issue. The next build returned HTTP 500 because FastAPI was absent at runtime. The final configuration uses a root ASGI entrypoint and the existing pinned `requirements.txt`. Vercel installed from that file, built the frontend, and promoted the working release. The app, engines, prompts, and benchmark data were preserved.

The unauthenticated production alias returned HTTP 200 for the frontend, JavaScript bundle, health check, sample feed, API docs, and OpenAPI JSON. OpenAPI exposed exactly `decision` and `evidence` as properties of the judging response. Generated deployment and scope aliases redirected to Vercel Authentication. The production alias is the public judging origin. [Production workbench](https://context-war-rho.vercel.app/) · [Health](https://context-war-rho.vercel.app/api/health) · [API docs](https://context-war-rho.vercel.app/docs)

| Live production smoke | HTTP | Verdict | Evidence | Measured engine latency |
| --- | ---: | --- | --- | ---: |
| `POST /api/context-war`, `examples/eligible.json` | 200 | `eligible` | D1, D3, D5 | — |
| Dashboard original inclusive threshold | 200 | `eligible` | P, G, B | 560.5 ms |
| Dashboard what-if with CGPA changed from 7.0 to 6.8 in `G` | 200 | `ineligible` | P, G | 673.7 ms |

All three responses had valid evidence IDs. The judging request returned exactly the two required fields. In fresh Chromium, the evidence inspector opened the source for `P`, and the simulator showed both decisions and the changed record. Returning to the workspace confirmed the original CGPA remained 7.0. The baseline engine was used in all three requests. No quota rejection occurred. These checks used **three of eight** requested Gemini calls and were not a benchmark rerun.

The Vercel production artifact is `c234658654a1c4223813912efe558505bf4076a4` (deployment `dpl_5CZhpRQSZGhqpQDXf4vvLVjWvM4g`). This report is a documentation follow-up to that deployed source. The public repository and its default branch were checked without authentication. The hackathon entry was not submitted. [Deployed source](https://github.com/saisangeeth-1/context-war/commit/c234658654a1c4223813912efe558505bf4076a4) · [Public repository](https://github.com/saisangeeth-1/context-war)

## M5.1 — 2026-12-19

Preserved checkpoint `7294ebc`. This was a frontend visual refinement. The backend, API client, analysis hook, benchmark fixtures, benchmark values, dependency manifests, and baseline production default were checked against that checkpoint. M5.1 made zero Gemini calls.

| Check | Actual result |
| --- | --- |
| Backend `unittest` | 53 passed |
| Backend pytest | 53 passed, 38 subtests passed |
| `pip check` | No broken requirements |
| Frontend Vitest | 5 passed |
| Chromium browser integration | 5 passed |
| TypeScript and Vite production build | Passed |

Rendered and visually inspected Case workspace, What-if simulator, and Benchmarks in both themes at desktop (1440 × 1000) and mobile (390 × 844) widths. Browser coverage checks horizontal overflow, theme persistence after reload, source and index synchronization, scenario comparison, and benchmark rendering. Workspace and simulator captures use controlled verdict fixtures. The benchmark captures display recorded M4 values. The loopback production build was also opened in the in-app browser.

The existing Starlette TestClient deprecation warning remains. Chrome was the browser used for the responsive checks. Browser-to-Gemini behavior was kept outside this visual verification.

## M5 — 2026-12-19

Started from clean checkpoint `45ca58c`. Backend baseline and proof-first implementations, provider wiring within the engines, prompts, verifier and benchmark labels were checked against that checkpoint. The dashboard adds a separate adapter, leaving the official two-field judging response covered by the existing contract tests.

| Check | Actual result |
| --- | --- |
| Backend `unittest` | 53 passed |
| Backend pytest | 53 passed, 38 subtests passed |
| `pip check` | No broken requirements |
| Frontend Vitest | 5 passed |
| Chromium browser integration | 3 passed |
| TypeScript and Vite production build | Passed |

Environment was Windows, Python 3.11.5, Node.js 26.14.0, npm 11.21.3, and installed Google Chrome. The existing Starlette TestClient deprecation warning remains. The local FastAPI origin served HTTP 200 for the production build and returned five labelled fictional samples. Browser tests loaded those samples through the Vite development proxy.

Dashboard tests used controlled providers for response format, real verifier summaries from extracted fixture data, fallback, sanitized invalid input, quota exhaustion, provider failures, and server-side task cancellation on disconnect. Frontend checks covered JSON upload and paste validation, case editing, duplicate IDs, evidence selection and filtering, latency display, experimental mode, cancellation, quota and provider errors, benchmark data, and original-versus-simulation isolation. Screenshots were checked at 1440 px desktop and 390 px mobile. The simulator screenshot shows controlled offline test results.

M5 made zero additional Gemini calls. The live browser-to-Gemini path awaits free-tier confirmation for a new live test. The dashboard exposes only proof details the verifier can support, and the case editor uses the existing provisional request schema. Public deployment remains pending.

## M4 — 2026-12-19

### Method and offline verification

Started from clean checkpoint `508694a`. Ran the repaired proof-first engine on the original 24-case set and used the already recorded M3.1 baseline scores for comparison. Those runs occurred separately. Both used `gemini-3.5-flash-lite`, the same case labels and the same baseline and extraction prompts. The repaired wire schema from M3.2 was used in M4.

Created 10 fresh 30-document packets with independently assigned verdicts and accepted evidence sets. Cases cover final-policy replacement chains, similarly named companies, compound exceptions, equal-authority conflicts, explicit numeric boundaries, dated corrections, and misleading records. Validated all gold evidence IDs locally and froze the fixture at Git blob `f96f83d7181000177bd067306f45b1bab1e399b9` before either mode saw a holdout packet. The holdout runs alternated mode order within each pair. [Holdout cases and labels](benchmark/holdout.py)

The shared cap was 70 Gemini requests, including fallback. Calls started at least 6.5 seconds apart under the previously confirmed 15 RPM, 250,000 TPM, and 500 RPD unbilled tier. The harness reserved a primary request for each scheduled attempt and halted on HTTP 429. Cases were attempted once without transport retries. Invalid or absent responses received zero decision and evidence points. Engine latency excludes pacing waits and includes fallback time where applicable. p95 uses the nearest-rank convention.

All 48 offline tests passed under `unittest` (0.141 s) and pytest (0.61 s, 36 passing subtests). `pip check` found no broken requirements. The existing Starlette TestClient deprecation warning remains.

### Original 24 cases

| Metric | Baseline (M3.1, recorded) | Repaired proof-first (M4) |
| --- | ---: | ---: |
| Correct decisions | 23/24 (95.83%) | 20/24 (83.33%) |
| Mean competition score / 100 | 94.10 | 83.33 |
| Mean evidence score / 60 | 55.76 | 50.00 |
| Invalid or absent responses | 0/24 | 4/24 (16.67%) |
| Mean latency | 950.4 ms | 2,162.8 ms |
| Median latency | 892.4 ms | 2,060.8 ms |
| p95 latency | 1,443.0 ms | 3,777.3 ms |
| Reported input / output tokens | 21,327 / 669 | 26,600 / 11,035 |
| Reported total tokens | 21,996 | 37,635 |
| Calls reporting token usage | 24/24 | 22/26 |
| Baseline fallback attempts | 0/24 | 2/24 (8.33%) |

The 20 valid proof-first responses all scored 100. Eighteen came from the deterministic verifier and two used baseline fallback (`cgpa-correction` and `unofficial-fact-rumor`, both `unsupported_proof`). Four cases received upstream HTTP 503 on extraction and scored zero without a decision or evidence. They were `conflicting-backlog`, `draft-versus-final`, `unofficial-policy-rumor`, and `wrong-student-and-company`. The baseline’s eight historical score losses remain listed in the M3.1 section. The separate run times limit what can be inferred about relative availability from this comparison.

### Paired 10-case holdout

| Metric | Baseline | Repaired proof-first |
| --- | ---: | ---: |
| Correct decisions | 10/10 | 10/10 |
| Mean competition score / 100 | 99.14 | 98.80 |
| Mean evidence score / 60 | 59.14 | 58.80 |
| Invalid or absent responses | 0/10 | 0/10 |
| Mean latency | 902.0 ms | 2,646.5 ms |
| Median latency | 885.5 ms | 2,535.1 ms |
| p95 latency | 1,103.8 ms | 3,626.9 ms |
| Reported input / output tokens | 9,557 / 274 | 16,000 / 7,075 |
| Reported total tokens | 9,831 | 23,075 |
| Calls reporting token usage | 10/10 | 13/13 |
| Baseline fallback attempts | 0/10 | 3/10 (30.00%) |

| Case | Engine | Decision | Gold evidence | Returned evidence | Score / 100 |
| --- | --- | --- | --- | --- | ---: |
| `holdout-denied-exception-rumor` | Baseline | `ineligible` | P, F, W | P, F, W, U | 91.43 |
| `holdout-conflicting-final-editions` | Proof-first | `insufficient_info` | P, Q, F | P, Q | 88.00 |

The baseline included the unofficial waiver rumor `U` as an extra citation. Proof-first cited both conflicting policy editions but omitted the student record `F` that establishes why the conflict changes the verdict for this student. The other holdout responses scored 100. Seven proof-first attempts produced deterministic proofs. Three returned full-credit baseline fallbacks:

| Case | Recorded fallback reason |
| --- | --- |
| `holdout-final-revision-chain` | `unsupported_proof` |
| `holdout-correction-by-ledger-date` | `invalid_references` |
| `holdout-disqualifier-with-scope-gap` | `invalid_references` |

The paired holdout used 23 live calls. Together with 26 calls on the original cases, M4 used **49 of 70** allowed requests. Five of the 49 were baseline fallbacks. No quota rejection occurred. A local audit checked the frozen fixture hash and timestamps, recomputed all scores from the recorded decisions and IDs, and reconciled the call journal with the metrics.

### Production recommendation

Keep **baseline** as the production default. It scored higher on the paired holdout (99.14 vs. 98.80) with equal correctness and response validity. It also had the higher original-set competition score (94.10 vs. 83.33), although the baseline and proof-first original runs occurred separately and all four proof-first losses there were provider 503s. On the holdout, proof-first took 2.9 times as long on average and used 2.3 times the reported tokens while falling back in three cases. The runtime setting remains `baseline`.

The holdout is small and synthetic. Each mode made one attempt per case, with no repeat-run estimate of variation. A 0.34-point holdout difference is descriptive. Verification also depends on extraction quality, and fallback results do not represent deterministic verification.

## M3.2 — 2026-12-19

### Diagnosis and repair

Started from clean checkpoint `ff29c7e`. Baseline and extraction used the same `POST /v1/interactions` endpoint, `gemini-3.5-flash-lite`, full packet input, `store: false`, and `text` response format with `application/json`. Their system prompts and response schema content differed. Baseline's schema has two fields and one evidence array. Extraction sent the full Pydantic schema, including upper bounds on nested arrays of policies, conditions, exceptions, predicates, values, and citations. [Interactions v1 request reference](https://aistudio.google.com/api-reference/interactions-api/create-interaction?api-version=v1)

Replaying the original extraction on `at-inclusive-boundary` reproduced HTTP 400 in 671.5 ms. A temporary transport reported only the HTTP status and allowlisted phrases. Gemini's error contained “too many states”, “schema”, and “constraint”. The diagnostic log contains no raw provider body, authentication header, or key. Google documents that bounded arrays multiply the number of states in its structured-output grammar. [Gemini structured-output schema complexity](https://aistudio.google.com/docs/structured-output#simplifying-complex-schemas)

Removed only `maxItems` from the extraction wire schema. Local Pydantic validation still enforces array maxima, and the wire schema retains types, references, required fields, and minimum item counts. The replay kept the same packet, model, and prompt. Gemini returned HTTP 200 in 2,229.6 ms with 1,797 reported tokens (1,240 input and 557 output). The unchanged deterministic verifier returned `eligible` with `B`, `G`, and `P`, matching the gold label. Baseline is the production default in code and `.env.example`. Experimental `proof_first` remains opt-in.

### Paired live check

After the repaired extraction passed, both modes ran on the original representative subset. Requests were paced at least 6.5 seconds apart. The milestone used eight live requests in total, including the failed original extraction, the successful smoke test, and six paired calls. No quota rejection, retries, or fallbacks occurred.

| Metric | Baseline | Experimental proof-first |
| --- | ---: | ---: |
| Correct decisions | 3/3 | 3/3 |
| Mean evidence score / 60 | 57.14 | 60.00 |
| Mean competition score / 100 | 97.14 | 100.00 |
| Invalid responses | 0/3 | 0/3 |
| Mean engine latency, excluding pacing waits | 1,041.9 ms | 2,146.5 ms |
| Total reported tokens | 2,738 | 5,692 |
| Fallbacks | 0/3 | 0/3 |

| Case | Baseline | Proof-first |
| --- | --- | --- |
| `at-inclusive-boundary` | `eligible` · P, G, B · 100 | `eligible` · B, G, P · 100 |
| `conflicting-cgpa` | `insufficient_info` · P, B, G, R · 91.43 | `insufficient_info` · G, P, R · 100 |
| `exception-denied` | `ineligible` · P, G, W · 100 | `ineligible` · G, P, W · 100 |

The single score difference was the baseline's extra `B` citation on the CGPA conflict. All three experimental results were verified, and the sample establishes live integration on these cases. Performance across the full dataset after the repair remains unmeasured. Baseline is the production default.

### Offline verification

On Python 3.11.5, all 48 tests passed with `unittest` (0.155 s) and pytest (0.67 s, 36 passing subtests). `pip check` found no broken requirements. The existing Starlette TestClient deprecation warning remains. New tests compare the two requests, check that the baseline's five-ID schema limit is retained, check the corrected extraction wire format, and reject oversized extraction output locally. The default and opt-in mode selection are also tested.

## M3.1 — 2026-12-19

### Method

The comparison started from clean commit `ab8af4c`. Both modes used `gemini-3.5-flash-lite` and the same 24 independently labelled 30-document packets. Their order alternated within each pair. The prompts and gold labels were frozen at the M3 checkpoint. Each mode used its existing provider and validation path directly from Python.

The participant confirmed an unbilled project with limits of 15 requests per minute, 250,000 tokens per minute, and 500 requests per day. The runner capped calls at 72, including fallback, and was configured to halt on HTTP 429 without retries. All 24 pairs completed in 48 calls. The shortest interval between request starts was 6.5004 seconds, and there was no quota rejection. The pre-run offline check passed all 46 tests, with the existing Starlette deprecation warning.

### Results

| Metric | Baseline | Proof-first |
| --- | ---: | ---: |
| Correct decisions / attempts | 23 / 24 (95.83%) | 0 / 24 (0.00%) |
| Mean evidence score / 60 | 55.76 | 0.00 |
| Mean competition score / 100 | 94.10 | 0.00 |
| Invalid or absent responses | 0 / 24 (0.00%) | 24 / 24 (100.00%) |
| Gemini HTTP status | 24 × 200 | 24 × 400 |
| Median engine latency | 892.4 ms | 667.9 ms |
| p95 engine latency | 1,443.0 ms | 913.0 ms |
| Input / output / thought tokens | 21,327 / 669 / 0 | Unreported |
| Total reported tokens | 21,996 | Unreported |
| Calls reporting token usage | 24 / 24 | 0 / 24 |
| Fallback frequency | 0 / 24 | 0 / 24 |

Each absent response counted as incorrect and scored zero. Latency measures the engine attempt, including any provider calls and local validation, with artificial pacing waits removed. p95 uses the nearest-rank observation. The proof-first times measure upstream rejections. A second local check recomputed every score from the returned verdict and evidence IDs against the frozen labels.

Gemini rejected every proof-first request before it supplied an extraction. The existing adapter classifies provider HTTP errors as unavailable, so none of these attempts reached deterministic verification or qualified for baseline fallback. This run recorded the status codes. The M3.2 replay identified the rejection reason above.

### Individual failures

All 24 proof-first cases received the same upstream HTTP 400 and returned no decision or evidence. Baseline earned full credit on the other 16 cases. Its eight score losses were:

| Case | Gold decision and evidence | Baseline decision and evidence | Score / 100 |
| --- | --- | --- | ---: |
| `missing-cgpa` | `insufficient_info` · P | `insufficient_info` · P, B | 80.00 |
| `missing-backlog` | `insufficient_info` · P | `insufficient_info` · P, G | 80.00 |
| `conflicting-cgpa` | `insufficient_info` · P, G, R | `insufficient_info` · P, B, G, R | 91.43 |
| `conflicting-backlog` | `insufficient_info` · P, B, X | `insufficient_info` · P, G, B, X | 91.43 |
| `backlog-correction` | `ineligible` · P, C | `ineligible` · P, G, C | 88.00 |
| `exception-issued` | `eligible` · P, W | `eligible` · P, G, W | 88.00 |
| `exception-unverified` | `insufficient_info` · P, G | `insufficient_info` · P, G, W | 88.00 |
| `wrong-student-and-company` | `eligible` · P, G, B | `ineligible` · P, G, B, J | 51.43 |

The single wrong verdict cited `J`, the policy for Lyra Labs. The question named Lyra, a separate drive. The baseline returned the expected decision on the other seven cases but included one extra citation in each.

### Production recommendation

Use `CONTEXT_WAR_MODE=baseline` for production. It returned a valid response on all 24 cases and averaged 94.10 points. Proof-first needs an extraction request that Gemini accepts before a paired rerun can assess its semantic accuracy on these cases. The M3.1 checkpoint records the recommendation and results with documentation changes only.

## M3 — 2026-12-19

### Offline verification

Started on clean M2 commit `2bc8dac`. All 22 existing tests passed before changes. The final suite used the same Windows Python 3.11.5 virtual environment as M2. The existing Starlette TestClient/HTTPX deprecation warning remains.

| Check | Result |
| --- | --- |
| `python -m unittest discover -s tests` | 46 passed in 0.131 s |
| `python -m pytest -q` | 46 passed and 36 subtests passed in 0.52 s |
| `python -m pip check` | No broken requirements found |

Controlled fixtures cover citation validation, threshold boundaries, numeric word and literal handling, draft and correction precedence, unresolved official conflicts, category membership, Boolean exceptions, proofs over five IDs, deterministic minimum unions, fallback validation and exact route output. Mock transport tests assert the complete packet is sent and distinguish provider HTTP errors from proof fallbacks.

The gold dataset contains 24 independently labelled 30-document packets. Its labels were assigned before either mode ran on the dataset. Fixture tests checked the labels and accepted IDs against the competition scoring contract. Those checks do not measure inference accuracy.

### Paired live benchmark

The M3 implementation checkpoint preceded the live run. See M3.1 above for the paired comparison. The M2 observation below used a different sample.

### Remaining limitations

Rule verification is deterministic given the extracted claims. The model still decides what to extract, how to interpret the passages, and which sources are authoritative. Citations and literal checks do not establish that all relevant rules were extracted or that their meaning was captured correctly. Complex expressions, implicit supersession and search bounds can trigger fallback. Prompt-injection behavior, production load, and official starter-schema compatibility remain unmeasured or unconfirmed.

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
