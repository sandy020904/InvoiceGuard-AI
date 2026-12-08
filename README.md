# InvoiceGuard AI: Kotha Sandeep Reddy

## The problem, in my words

Accounts clerks receive supplier invoices in many layouts and retype them into a payment system. A duplicated invoice or a misread total can turn into a costly mistake. InvoiceGuard AI displays the source beside extracted fields, calls out discrepancies and local duplicate candidates, and lets a clerk correct the record before marking it ready for downstream processing.

## Questions I asked (and the answers), and questions I'd still ask

The proposed questions cover payment-system integration, approval policy, local tax and currency rules, and privacy. No customer outreach or answers were supplied. [Questions & Assumptions](docs/QUESTIONS_AND_ASSUMPTIONS.md)

## Assumptions I made

One English-language supplier invoice arrives per PDF, PNG or JPEG. The default limits are 15 MB and 10 PDF pages. Due date and purchase order number are optional. Approval requires a source classified as a standard invoice plus the vendor, invoice number, date, currency, total and line items. A clerk can flag or reject unsupported or unclassified records. Duplicate screening uses the local database. The demo uses synthetic documents and a single shared clerk identity. The CSV format is a proposed handoff.

## What I built and how to run it

React, TypeScript, Vite, Tailwind CSS and Lucide render the clerk workspace. FastAPI, Pydantic, SQLAlchemy and SQLite manage upload, versioned review, auditing and export. PyMuPDF and Pillow extract embedded text and render previews. OpenRouter extracts the printed fields by default when its key is configured. Python independently verifies them using Decimal. [Architecture and CSV schema](docs/ARCHITECTURE.md)

Use Python 3.11+ and Node.js 22 with npm. In `.env`, set `AI_PROVIDER=openrouter`, keep `OPENROUTER_MODEL=nvidia/nemotron-3.5-super-vl:free`, and add your server-side `OPENROUTER_API_KEY`. Start from the workspace root in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
npm.cmd --prefix frontend ci
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port 8000
```

In a second terminal from the workspace root:

```powershell
npm.cmd --prefix frontend run dev
```

Open http://localhost:5173 and choose **Upload Invoice**. Select `sample_invoices/T01-clean.pdf`, then choose **Upload and extract**. For a single-process local preview of the production frontend, run `npm.cmd --prefix frontend run build` before starting Uvicorn and open http://127.0.0.1:8000.

On Linux or macOS, use `python3.11 -m venv .venv`, `cp .env.example .env`, and substitute `.venv/bin/python` and `npm` for the PowerShell commands.

| Setting | Purpose |
| --- | --- |
| AI_PROVIDER | Set to `openrouter` or `gemini`. If omitted, the server selects OpenRouter when an OpenRouter key is set and uses the existing Gemini configuration otherwise. |
| OPENROUTER_API_KEY and OPENROUTER_MODEL | Server-side key and an exact free vision model ID. The default is `nvidia/nemotron-3.5-super-vl:free`. |
| GEMINI_API_KEY and GEMINI_MODEL | Server-side key and multimodal structured-output model for Gemini. |
| DATABASE_URL and UPLOAD_DIR | SQLite database and original document storage. Use paths relative to the working directory or explicit absolute paths. |
| MAX_UPLOAD_MB and MAX_PDF_PAGES | Upload limits, default 15 MB and 10 pages. |
| APP_ENV | development for loopback use, production for credential-gated HTTPS deployment, test for provider injection in tests. |
| CLERK_DISPLAY_NAME | Prototype audit actor. Defaults to Demo Clerk. |
| DEMO_USER and DEMO_PASSWORD | Production credentials. Set a unique password of at least 16 characters. |
| PORT | Assigned by Render for hosted deployment. Local Uvicorn commands use --port. |

OpenRouter extraction requires a model with image input and structured JSON output and routes requests at zero model cost. The interface and existing records load without an extraction key. [OpenRouter models API](https://openrouter.ai/docs/api/api-reference/models/get-models)

The Render Blueprint builds the frontend with npm and starts FastAPI on Render's native Python runtime. [Deployment instructions](docs/DEPLOYMENT.md)

Run automated tests and generate the production frontend:

```powershell
.\.venv\Scripts\python.exe -m pytest -q backend/tests
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
$env:PLAYWRIGHT_CHANNEL = 'msedge'
npm.cmd --prefix frontend run test:e2e
```

Use installed Edge on Windows, or install Playwright Chromium with `npx playwright install chromium` from frontend and omit PLAYWRIGHT_CHANNEL. Browser tests use a test-only provider and a fresh database. The application never falls back to that provider.

To generate the fixtures and run real verification from the root:

```powershell
.\.venv\Scripts\python.exe -m scripts.generate_test_invoices
notepad .env
.\.venv\Scripts\python.exe -m scripts.verify_invoices
```

Configure the intended provider in .env before the final command. For a focused check, append `--case T03 --case T10` to the benchmark command. The benchmark spaces OpenRouter requests at least four seconds apart and stops sending requests if it receives a rate-limit response. The script saves results.json and REPORT.md for each timestamped run under verification_runs. It returns 2 when live verification was unconfigured, 1 for failed cases, and 0 when all cases meet the stated expectations. Preserve earlier runs when retesting.

## How I checked it works

The initial OpenRouter benchmark passed 13 of 15 fictional cases. The model missed a printed amount due on a low-contrast image and repeated a PO number in the invoice number field. Both cases passed the targeted retest after tightening the extraction instructions and adding source-classification checks to approval. The full rerun passed 12 of 15, with the purchase order still correctly blocked despite a missing date, one provider transport error and one ambiguous-currency miss. Automated checks passed with 50 backend tests, 5 frontend tests and 1 mock-provider browser test. [Verification log and live reports](docs/VERIFICATION_LOG.md)

## How I used AI tools

Codex assisted with architecture, implementation, test generation, debugging, documentation and code review. ChatGPT assisted with the master specification. The primary runtime extractor is OpenRouter with `nvidia/nemotron-3.5-super-vl:free`. Gemini remains available as an explicitly selected alternative. [AI usage](docs/AI_USAGE.md)

## What I'd do next with more time

Validate the approved CSV format with the council, import historical payments and link purchase orders and vendor master data. Harden duplicate detection with council vendor IDs. Add authenticated roles and multi-stage approvals, secure storage with retention and residency controls, and better evidence localization. Benchmark extraction on representative data and add monitoring, a durable processing queue and a stronger audit store.

The take-home prototype uses in-process extraction and local SQLite storage. It supports standard invoices and a limited set of tax layouts. Shared demo accounts and free-tier persistence are unsuitable for real council financial data. [Deployment and storage limits](docs/DEPLOYMENT.md)

## Demo

- [Local screen recording with the test provider](docs/LOCAL_DEMO.webm)
- Candidate’s 3–5 minute video link — [to be supplied]
- Hosted link — [deployment pending]
- [Demo script](docs/DEMO_SCRIPT.md)
- [Final submission checklist](FINAL_SUBMISSION_CHECKLIST.md)

"# InvoiceGuard-AI" 
