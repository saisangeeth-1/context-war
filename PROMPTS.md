# AI usage and development log

## 2026-12-19 — Retrospective planning summary

Prior planning took place in a separate ChatGPT conversation. This is an honest retrospective summary rather than a verbatim transcript. The plan was provided to the AI in a master brief for the new conversation.

Decisions: choose Klymb's Context War, use a new independent repository, prioritize decision and evidence accuracy, give the model the full packet initially, use FastAPI/Pydantic and React/Vite/TypeScript, choose an unbilled Gemini project with possible provider fallback, preserve minimal evidence and separate the judging route from dashboard explanations. Add a what-if simulator and measure any claimed advantage against a plain model baseline. Do not train an LLM, reuse prior projects, enable paid billing, hardcode case answers, or use real student information.

## 2026-12-19 — M1 foundation

Tool: ChatGPT (AI coding and research assistance), local Python/Git environment.

Actual participant prompt: "bro we are going to start officially"

The preceding master brief directed the assistant to acknowledge context, verify the official challenge contract and set up the project foundation; it specified the endpoint, schema constraints, provider abstraction, evidence quality goals, test strategy and documentation requirements.

Development decisions and observations:
- Checked the official public challenge. Output and scoring rules were verified; exact request field names were not published there. Participant agreed to check dashboard for possible starter files.
- Chose a provisional case_id/question/documents[id,text] request schema. Do not treat this as confirmed official format.
- Created a fresh Git repo; no prior application source was reused.
- Implemented Pydantic request/response checks and an injected provider interface. The actual model system prompt lives in `backend/app/prompts.py`.
- Chose Google's documented stable Interactions REST API v1 with a configurable model and key, stateless calls and structured JSON output. Compared against the current pricing docs; project-level free eligibility remains unverified.
- Chose direct HTTPX rather than adding another SDK for M1. Did not introduce RAG or a vector database because the initial input packet is small and evidence recall is crucial.
- Added independent scoring helper and local synthetic sample with conflicting draft and informal statement.
- Verified 22 offline tests. All provider outputs during tests were controlled fakes or HTTP transport mocks, not real Gemini inference.
- No deployment, frontend, proof-first semantic verification, benchmark improvement or free-tier API test is claimed.
- A deprecation warning from Starlette's test client was observed but did not fail the test suite. Revisit if dependencies change.

No API key, account details or real student data were used.

## 2026-12-19 — M2 live Gemini and baseline verification

The participant asked Codex to preserve M1, rerun the offline suite and verify the configured Gemini model through a minimal request and the local FastAPI route. They required free-tier usage, the existing API contract and an M2 Git checkpoint. They configured the ignored `.env` and confirmed free-tier access with paid billing disabled before inference.

- Created the project virtual environment using the available Python 3.11.5 installation and installed the existing runtime and test requirements. Both test runners passed all 22 tests.
- Sent the prompt `Reply with OK.` to `gemini-3.5-flash-lite` in a stateless request with minimal thinking and a 16-token output limit. Gemini completed the request with HTTP 200 and reported 7 total tokens.
- Started local Uvicorn and sent `examples/eligible.json` through the judging route. The model received the existing `BASELINE_PROMPT` and complete synthetic packet. Gemini completed the request with HTTP 200 and reported 410 total tokens.
- Validated the live `eligible` decision and evidence IDs `D1`, `D3` and `D5`. The competition formula awarded 100/100 against the synthetic fixture. Timing and usage are in [TEST_REPORT.md](TEST_REPORT.md).
- Used a temporary HTTP transport wrapper to measure the live provider response. It passed through the production adapter's request and response and recorded only status, timing and allowlisted metadata. The verification kept the M1 request schema, response schema and model prompt intact.

## 2026-12-19 — M3 proof-first reasoning

The participant asked Codex to preserve the selectable model-only baseline and the two-field judging response. The request specified a separate sourced extraction, deterministic rules, minimal evidence, labelled fictional packets, and paired benchmarking within confirmed remaining free-tier quota.

- Preserved the M2 baseline prompt verbatim. Added `EXTRACTION_PROMPT` in `backend/app/prompts.py`. Its opening instruction is “Extract sourced claims for a deterministic checker. Do not decide eligibility.” It requires verbatim excerpts, target scoping, explicit correction links, and an unsupported issue when the rules cannot be faithfully represented.
- Used typed Python predicates, exact decimal comparisons, official-record precedence, exception proofs, and bounded evidence-set minimization. Chose a conservative supersession rule that requires an explicit old-document ID and matching prior citation. Added an allowlist of small number words after reviewing M2's natural-language backlog record.
- Used `proof_first` as the default with a selectable `baseline` mode. When a supported proof cannot be produced, the engine records the fallback reason internally and uses the M2 provider if enabled. Provider outages retain HTTP error status.
- Wrote the labels for all 24 packets before model evaluation. Covered the required outcomes and edge cases, including a pair where the CGPA alone changes and distractors that instruct the model to falsify the answer. The representative set covers an inclusive boundary, an official conflict, and a denied exception.

## 2026-12-19 — M3.1 live comparative benchmark

The participant authorized both modes on all 24 labelled packets after confirming the free-tier limits and disabled paid billing. They capped the run at 72 API requests including fallback, required conservative pacing and a stop on quota exhaustion, and froze the prompts and gold labels for the initial comparison.

- Reused the model requests, prompts, schemas, validators, and scoring from `ab8af4c`. The live harness only added pacing, a hard request cap, alternating pair order, and measurements. The key stayed in the ignored local `.env`.
- Completed all 24 pairs in 48 calls with no retries, fallbacks, or quota rejections. Baseline returned 24 valid responses with 23 correct decisions. Its one wrong verdict cited a different company's policy. All 24 proof-first extraction calls returned HTTP 400 before verification. The run retained the original extraction configuration and did not tune the evaluation data in response to those failures.
- Recommended `baseline` for production based on its valid-response rate and 94.10 mean competition score. The aggregate metrics, latency, token usage and individual failures are in [TEST_REPORT.md](TEST_REPORT.md).

## 2026-12-19 — M3.2 extraction integration repair

The participant requested a timeboxed diagnosis of the live HTTP 400, a minimal repair, regression tests, and a gated live check with a 16-request cap. They directed that `baseline` be the production default and that the proof-first verifier and benchmark labels be preserved.

- Replayed the original extraction request on the inclusive-boundary packet. Sanitized diagnostics captured HTTP 400 and the provider's phrases “too many states”, “schema”, and “constraint”. The baseline and extraction shared the v1 endpoint, model, stateless request, input packet, and JSON response format. Their system prompts and response schemas differed.
- Removed array `maxItems` from the schema sent by `GeminiExtractor` while retaining the bounds locally. Replayed the same packet and prompt and obtained HTTP 200 and a verified `eligible` decision. The extraction and baseline prompts, deterministic verifier, and gold labels were preserved.
- Set `baseline` in the runtime defaults and `.env.example`. `proof_first` remains an experimental opt-in. After the successful smoke test, both modes were scored on three labelled packets. Baseline averaged 97.14/100 and proof-first averaged 100.00/100. The eight live calls included the diagnosis and smoke test. [Test report](TEST_REPORT.md)

## 2026-12-19 — M4 accuracy validation and production selection

The participant requested a full evaluation of repaired proof-first against the existing 24 cases and a separate paired evaluation on 10 independently labelled holdout packets. They required frozen prompts and labels, a 70-request cap including fallback, and approval before changing the production default.

- Authored the holdout from fictional placement records, reviewed each gold verdict and minimal evidence set before inference, and recorded the holdout's Git blob before either mode saw it. The original labels, system prompts, verifier, and provider implementations were preserved.
- Reused M3.1 baseline responses for the original-case comparison. The new holdout comparison ran each packet through both modes, alternating their order. Timing excluded pacing waits, and provider failures were scored as absent responses.
- The original-set proof-first mean was 83.33/100 versus the historical baseline's 94.10. Its 20 valid responses all earned 100, while four upstream HTTP 503s yielded zero. Two of the 20 valid responses used baseline fallback.
- On the paired holdout, both engines got all ten verdicts correct. Baseline scored 99.14/100 and proof-first scored 98.80/100. Each missed one evidence set, and proof-first used fallback on three additional packets. The run made 49 of the 70 allowed calls, with no quota rejection.
- Recommended retaining the `baseline` production default based on competition scores, correctness, availability, and the higher latency, tokens and fallback count observed for proof-first. The recommendation is recorded without a configuration change. [M4 results and individual failures](TEST_REPORT.md)

## 2026-12-19 — M5 workbench and what-if simulator

The participant requested a React, Vite, TypeScript, Tailwind and Lucide workbench for fictional cases, evidence inspection, isolated simulations, and real M4 benchmark results. They required a frozen engine and prompt implementation, baseline by default, and preservation of the exact two-field judging response.

- Used a separate FastAPI dashboard adapter to time the existing engine call and expose its validated response, requested and actual engine, supported proof summaries, and fallback status. The browser renders source excerpts from the verifier's validated citations. Provider errors are mapped to stable dashboard error codes without forwarding upstream bodies.
- Built original and simulation packet editors with independent state. A simulation starts from a snapshot and compares both results under the same selected mode. Editing a packet invalidates its previous result. The dashboard handles browser cancellation and the backend cancels a pending task when it detects a disconnect.
- Verified sample loading through the real Vite proxy, JSON import, custom records, source inspection, engine selection, fallback, quota and provider failure display, and simulator isolation with offline tests. The viewport checks and screenshots used local Chrome. The simulator screenshot uses controlled test verdicts. M5 made zero live Gemini calls.

## 2026-12-19 — M5.1 visual identity and UI refinement

The participant requested a premium research and evidence workstation, with parchment and graphite surfaces, forest controls, semantic verdict colors, compact navigation, and coherent light and dark modes. The API contract, engines, benchmark values, and simulation behavior were to be preserved, with zero additional Gemini calls.

- Proposed an editorial research-desk direction using serif headings and source text, sans-serif controls, and monospaced IDs. Mobbin was listed as installed, but its search tools were unavailable in the session. Reviewed public Mobbin references for a dense index, document previews, and dark-mode continuity. [Linear dark-mode reference](https://mobbin.com/explore/screens/cc5d476b-5ba1-4bc2-bcf3-d6dcc9a636a3) · [Document preview reference](https://mobbin.com/explore/screens/cfa36fb8-df14-45fc-a1b5-1ca784934374)
- Created a compact graphite header and shared palette for both themes. Made the source reader the largest desktop pane, positioned results ahead of the index on mobile, and paired benchmark score summaries with their metric tables. Added no visual assets or dependencies.
- The first visual pass showed that evidence links could open the right source while the corresponding index row stayed offscreen. Synchronized the index scroll with the selected source and regression-tested both viewport sizes.

## 2026-12-20 — M6 deployment and submission preparation

The participant authorized a public GitHub repository and a single-origin production deployment in their existing Vercel Hobby account. They required a history and secret audit, capped live inference at eight requests, and reserved the hackathon submission for themselves.

- Used the user's GitHub and Vercel device authorizations, verified the target scope's Hobby plan, and created separate `context-war` resources. Stored the Gemini key as a sensitive production variable using standard input. Uploaded Git archives containing committed source only.
- The initial production alias returned HTTP 404 because Vercel created no application output. An explicit FastAPI preset ran the Vite build, but the next deployment returned HTTP 500. Sanitized runtime logs identified a missing `fastapi` module. Replaced the deployment-only `pyproject.toml` with a minimal root `app.py`, so Vercel installs the existing `requirements.txt` and loads the same ASGI app.
- Verified the public repository and production alias without credentials. Sent the existing synthetic example to the judging endpoint, then ran an original and modified packet in a fresh Chromium browser. The inspector resolved policy `P` and lowering simulated CGPA from 7.0 to 6.8 flipped the verdict while preserving the original. The three live calls were within the eight-request cap. [Public deployment](https://context-war-rho.vercel.app/) · [M6 results](TEST_REPORT.md)
