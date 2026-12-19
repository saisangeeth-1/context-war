# Context War — Proof-First AI Decision Engine

Mission 01 / Klymb Vibe Code Hackathon, December 19–20, 2026.

**Checkpoint M4: accuracy validation and production engine selection.** The original benchmark contains 24 fictional cases. M4 added 10 independently labelled holdouts. Each packet contains 30 documents. See [TEST_REPORT.md](TEST_REPORT.md) for the original-case comparison and paired holdout results.

## Challenge

Evaluate a fictional placement eligibility question using a supplied packet of records.
Return a verdict and one to five unique, supplied evidence IDs. The judging endpoint is
`POST /api/context-war`. Decision accuracy is worth 40 points; evidence accuracy
is worth up to 60. See the [official challenge](https://www.klymb.ai/hackathons/klymb-vibe-code).

The public rules confirm the route and output but do not specify exact request field names.
Our provisional request uses `case_id`, `question`, and `documents` containing `id` and `text`.
Confirm or adapt these names against any official starter files before submission.

## Decision modes

```
Full packet → Gemini extraction → citation validation → Python verification
            → smallest complete evidence set → decision and evidence IDs
```

The production default is `CONTEXT_WAR_MODE=baseline`. Set `CONTEXT_WAR_MODE=proof_first` in the environment or local `.env` before starting FastAPI to opt into the experimental verifier. Both modes send the entire packet in a stateless Gemini request and return exactly the same two response fields.

- **Proof-first** extracts scoped policies, predicates, facts, exceptions, and unresolved issues with source IDs and verbatim excerpts. Python validates references, recomputes missing facts and conflicts, applies precedence, and evaluates decimal thresholds, boolean and categorical equality, and categorical membership. It uses a proof containing one established disqualifier when possible. Every applicable requirement must pass for eligibility.
- **Evidence selection** considers complete proofs and chooses the smallest union of IDs. It breaks ties by sorted ID and preserves competing evidence alternatives so an overlapping document can support multiple requirements. An over-limit proof or exhausted search budget triggers fallback.
- **Baseline** uses the M2 prompt and response schema. Proof-first may use this same provider as a logged fallback when extraction fails validation or no supported proof can be constructed. A fallback result has no independent proof. An unavailable provider yields HTTP 503, and an invalid interaction or fallback result yields 502.

### Verification limits

Gemini identifies relevant rules, facts, authority, scope, and semantic meaning. Python checks that excerpts occur in the cited documents and that numeric and categorical literals occur in their support. Quotation matching cannot establish attribution, Boolean polarity, extraction completeness, or whether all relevant exceptions were found. Documents are supplied as data, and the prompts direct Gemini to ignore embedded instructions. Injection resistance remains an empirical question.

Supported rules consist of required predicates and optional conjunctions that can satisfy an individual requirement. Numeric inputs use compatible units and plain decimal values. Explicit supersession must identify a cited older document in the new quotation and resolve within the same scope. Complex rule logic, implicit correction links, unit conversion and ambiguously scoped policies may require fallback. Missing-fact proofs cite the applicable requirement. Conflict proofs also cite the competing records. Proof search is bounded at five IDs and 512 retained alternatives per combination.

## Local setup

Python 3.12 is recommended. M2 and M3 were verified on Windows with Python 3.11.5. Start in this repository's root.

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

## Paired live benchmark

The labels in [benchmark/cases.py](benchmark/cases.py) were assigned before inference. After confirming remaining free-tier quota and disabled paid billing, run the three representative packets through both modes:

```bash
python -m benchmark.run --confirmed-free-tier
```

The default run uses up to eight calls, including up to two fallbacks. Use `--case` to choose up to three cases and `--fallback-limit 0` to measure extraction and verification without fallback. The report includes per-case response, score, provider status, latency, token usage, and fallback status. The runner stops on an unavailable provider.

The M4 holdout labels were frozen before either engine ran on those packets. Baseline scored 99.14/100 and proof-first scored 98.80/100, with 10/10 correct decisions and zero invalid responses in both modes. The original-case comparison uses baseline observations from M3.1 and is reported separately. M4 recommends retaining `baseline` as the production default. [Holdout labels](benchmark/holdout.py) · [Full results](TEST_REPORT.md)

## Submission status

- Live deployment URL: **not yet available**.
- Deployed Git commit: **not yet deployed**.
- Public GitHub repository: **not yet created**.
- AI usage log: [PROMPTS.md](PROMPTS.md).
- Only fictional records should be used. Free-tier data terms permit Google to use content to improve products; `store=false` makes the API call stateless but is not a broader privacy guarantee.
- No secrets should appear in the public repo, documentation or demo.
- Public-hosting quotas and abuse protection remain open. The provisional request field names still need confirmation against official starter materials.
- Built with AI assistance using ChatGPT. Development began December 19 after the event kickoff. Earlier project code was not reused.

## References

- [Official Klymb challenge](https://www.klymb.ai/hackathons/klymb-vibe-code)
- [Gemini Interactions REST API v1](https://aistudio.google.com/api-reference/interactions-api/create-interaction?api-version=v1)
- [Structured output](https://aistudio.google.com/docs/structured-output)
- [Interactions API data retention](https://aistudio.google.com/docs/interactions-overview#data-storage-retention)
- [Gemini pricing](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite)
