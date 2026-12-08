# Submission summary

InvoiceGuard AI is a clerk-facing application for extracting, verifying and reviewing supplier invoices. It shows the original beside editable fields, validates arithmetic using Decimal, and looks for duplicates before approval. Workflow decisions are audited and approved records can be exported to CSV for downstream processing.

The prototype assumes standard English invoices, required vendor/number/date/currency/total/line items, optional due date and PO, a single synthetic-data workspace and local duplicate history. Approval is a human decision. The application has no payment integration.

Codex assisted with architecture, implementation, tests, debugging, review and documentation. ChatGPT assisted with the master specification. The application uses OpenRouter with `nvidia/nemotron-3.5-super-vl:free` for live extraction. Gemini remains available as an optional configuration. The [verification log](VERIFICATION_LOG.md) records the baseline, both initial extraction errors, the fixes and retest results.

The original live benchmark passed 13 of 15 synthetic cases. Both targeted retests passed. The full rerun passed 12 of 15 and returned 14 extractions. T03 passed again. T10 remained correctly blocked and had a missing date compared with the fixture. T12 hit a provider transport error, and T15 returned an unsupported currency inference from an ambiguous symbol. T12 and T15 passed a separate follow-up. All recorded outcomes remain in the verification evidence.

Known limits include synthetic-only demo data, incomplete evidence on scans, provider variability, in-process extraction, local duplicate history, no council-authenticated permissions or approved retention policy, and ephemeral storage on Render Free.

- GitHub repository — [candidate to supply after reviewing source]
- Live demo — [deployment not performed]
- [Local synthetic walkthrough with the test provider](LOCAL_DEMO.webm)
- Candidate video link — [candidate to supply]
- Actual candidate time spent — [candidate to fill in]
- [Final submission checklist](../FINAL_SUBMISSION_CHECKLIST.md)

