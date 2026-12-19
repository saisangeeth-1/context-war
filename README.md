# Context War — Proof-First AI Decision Engine

Mission 01 / Klymb Vibe Code Hackathon, December 19–20, 2026.

**Checkpoint M1: API foundation.** This is a new project, independent of Smart Fleet, JARVIS, and any other project. It is not yet ready for judging. No public deployment, live provider call, independent rule verifier, benchmark, or frontend has been completed.

## Challenge

Evaluate a fictional placement eligibility question using a supplied packet of records.
Return a verdict and one to five unique, supplied evidence IDs. The judging endpoint is
`POST /api/context-war`. Decision accuracy is worth 40 points; evidence accuracy
is worth up to 60. See the [official challenge](https://www.klymb.ai/hackathons/klymb-vibe-code).

The public rules confirm the route and output but do not specify exact request field names.
Our provisional request uses `case_id`, `question`, and `documents` containing `id` and `text`.
Confirm or adapt these names against any official starter files before submission.

## Architecture at M1

```
HTTP request → Pydantic input validation → DecisionProvider → Gemini (stateless)
             → strict response + supplied evidence-ID validation → judging JSON
```

The model receives the entire document packet. No database, RAG, account system, or custom model training is required.
The provider prompt describes precedence, corrections, disqualifying conditions, and insufficient evidence.
These instructions are **not** proof that the model follows them. M2/M3 will measure the baseline and implement structured fact/rule extraction, deterministic verification, conflict resolution and minimal evidence selection.
The scoring helper supports independent decision points and best matching accepted evidence sets.

## Local setup

Python 3.12 recommended. Start in this repository's root.

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

macOS/Linux:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
```

Open [Google AI Studio](https://aistudio.google.com/apikey), create an independent unbilled project and key, then confirm free-tier availability in the project and rate-limits dashboard. Put the key in **local** `.env` (never upload or commit it). Leave billing disabled. The configured model is `gemini-3.5-flash-lite`. The choice is provisional until quota and model availability are verified using the actual project. Google lists free text input and output for this model on its [pricing page](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite).

Run using your virtual environment's Python:

```bash
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

If not activating the environment, use the corresponding full Python path above in place of `python`.

- API documentation: http://127.0.0.1:8000/docs
- Liveness: http://127.0.0.1:8000/api/health

The health endpoint indicates that the HTTP server responds; it does **not** establish Gemini readiness.

## Provisional API example

Request body (see `examples/eligible.json` for a larger synthetic packet):

```json
{
  "case_id": "synthetic-example",
  "question": "Does Mira qualify for Orion?",
  "documents": [
    {"id": "D1", "text": "Orion final policy: CGPA at least 7.0; zero active backlogs."},
    {"id": "D2", "text": "Official record: Mira CGPA 7.2; zero active backlogs."}
  ]
}
```

Expected illustrative response (not a live test result):

```json
{"decision": "eligible", "evidence": ["D1", "D2"]}
```

- Allowed decisions: eligible, ineligible, insufficient_info.
- Evidence: one to five distinct IDs that exist in the request.
- HTTP 422 for invalid input; HTTP 502 for invalid model output; HTTP 503 when the model is unavailable.
- Provider failures are never presented as legitimate insufficient-information decisions.

In PowerShell:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/context-war -Method Post -ContentType 'application/json' -InFile examples/eligible.json
```

This invokes the configured real provider; verify your unbilled project before running it.

## Testing

Offline checks (no API key, network, or quota use):

```bash
python -m unittest discover -s tests -v
```

The suite is also pytest-compatible:
```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

See [TEST_REPORT.md](TEST_REPORT.md) for actual outcomes and limitations.

## Submission status

- Live deployment URL: **not yet available**.
- Deployed Git commit: **not yet deployed**.
- Public GitHub repository: **not yet created**.
- AI usage log: [PROMPTS.md](PROMPTS.md).
- Only fictional records should be used. Free-tier data terms permit Google to use content to improve products; `store=false` makes the API call stateless but is not a broader privacy guarantee.
- No secrets should appear in the public repo, documentation or demo.
- The model may still make incorrect decisions or select nonminimal evidence; automated schema checks do not establish semantic correctness.
- Public-hosting quotas, abuse protection, model fallback, independent verification, and measured benchmark results remain unfinished.
- Built with AI assistance using ChatGPT. Development began December 19 after the event kickoff. Earlier project code was not reused.

## References

- [Official Klymb challenge](https://www.klymb.ai/hackathons/klymb-vibe-code)
- [Gemini Interactions REST API v1](https://aistudio.google.com/api-reference/interactions-api/create-interaction?api-version=v1)
- [Structured output](https://aistudio.google.com/docs/structured-output)
- [Interactions API data retention](https://aistudio.google.com/docs/interactions-overview#data-storage-retention)
- [Gemini pricing](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite)
