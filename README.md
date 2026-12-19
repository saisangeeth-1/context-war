# Context War — Proof-First AI Decision Engine

Mission 01 / Klymb Vibe Code Hackathon, December 19–20, 2026.

**Checkpoint M2: live Gemini baseline verified locally.** The offline suite passed all 22 tests. A live `POST /api/context-war` for `examples/eligible.json` returned `{"decision":"eligible","evidence":["D1","D3","D5"]}` and earned 100/100 against the synthetic fixture. The request took 793.1 ms end to end, and Gemini reported 410 total tokens. See [TEST_REPORT.md](TEST_REPORT.md) for both live calls and the verification limits.

## Challenge

Evaluate a fictional placement eligibility question using a supplied packet of records.
Return a verdict and one to five unique, supplied evidence IDs. The judging endpoint is
`POST /api/context-war`. Decision accuracy is worth 40 points; evidence accuracy
is worth up to 60. See the [official challenge](https://www.klymb.ai/hackathons/klymb-vibe-code).

The public rules confirm the route and output but do not specify exact request field names.
Our provisional request uses `case_id`, `question`, and `documents` containing `id` and `text`.
Confirm or adapt these names against any official starter files before submission.

## Baseline architecture

```
HTTP request → Pydantic input validation → DecisionProvider → Gemini (stateless)
             → strict response + supplied evidence-ID validation → judging JSON
```

The model receives the entire document packet. No database, RAG, account system, or custom model training is required.
The provider prompt describes precedence, corrections, disqualifying conditions, and insufficient evidence.
The M2 run measured one synthetic case. Structured fact and rule extraction, deterministic verification, conflict resolution and minimal evidence selection remain future work.
The scoring helper supports independent decision points and best matching accepted evidence sets.

## Local setup

Python 3.12 is recommended. M2 was verified on Windows with Python 3.11.5. Start in this repository's root.

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

macOS/Linux:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
test -f .env || cp .env.example .env
```

Create an unbilled project and key, then confirm free-tier access and disabled paid billing before making inference requests. Put the key in the ignored local `.env`. The M2 project successfully used `gemini-3.5-flash-lite` after the participant confirmed both settings. Quota and access depend on the project. [Google AI Studio](https://aistudio.google.com/apikey) · [Gemini pricing](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite)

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
