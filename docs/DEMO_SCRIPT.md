# Demo script

Use fictional samples and a fresh local database. After completing the [README setup](../README.md#what-i-built-and-how-to-run-it), configure OpenRouter in `.env` and run from the repository root in PowerShell.

```powershell
npm.cmd --prefix frontend run build
$demoRun = [Guid]::NewGuid().ToString('N')
$env:APP_ENV = 'development'
$env:AI_PROVIDER = 'openrouter'
$env:OPENROUTER_MODEL = 'nvidia/nemotron-3.5-super-vl:free'
$env:DATABASE_URL = "sqlite:///./data/demo-$demoRun/invoiceguard.db"
$env:UPLOAD_DIR = "./data/demo-$demoRun/uploads"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Model responses can take tens of seconds. Let uploads finish in order. For a short recording, trim the waiting time or start with records prepared in this same demo database and disclose any cuts.

| Sequence | Exact file in `sample_invoices/` | What to show |
| --- | --- | --- |
| 1 | `T01-clean.pdf` | Upload and wait for live extraction. Compare the fields and totals with the preview, confirm review and approve the invoice. |
| 2 | `T04-wrong-total.pdf` | Compare printed GBP 130.00 with the calculated GBP 120.00. Show the validation blocker and flag for follow-up. |
| 3 | `T05-exact-copy.pdf` | Upload after T01 is approved. Show the exact-byte duplicate and the approved original. |
| 4 | `T10-purchase-order.pdf` | Show the document heading, populated purchase-order field, blank invoice identifier and blocking document-type check. |

Optional scan examples are `T02-scan.png` for raster extraction and `T03-messy.jpg` for low-contrast text. Compare the printed Amount due against the extracted result. If a live response differs from prior results, show the discrepancy and explain the review step. Use **History** and **Export approved CSV** to finish.

Explain the roles of OpenRouter extraction, deterministic Python validation and clerk approval. The existing [local recording](LOCAL_DEMO.webm) uses the test provider. Add the candidate's narrated 3–5 minute recording link to the README and submission summary once available.
