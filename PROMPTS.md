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
