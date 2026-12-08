# Architecture

```mermaid
flowchart LR
  Clerk --> React
  React --> FastAPI
  FastAPI --> Parser["PDF and image processing"]
  Parser --> Provider["OpenRouter (primary) or Gemini (optional)"]
  Provider --> Schema["Pydantic invoice schema"]
  Schema --> Checks["Independent Decimal checks"]
  Schema --> Duplicate["Hash and identity matching"]
  Checks --> SQLite
  Duplicate --> SQLite
  SQLite --> Review["Clerk review and correction"]
  Review --> FastAPI
  SQLite --> Audit["Audit and approved CSV"]
```

1. The browser sends file bytes with a display filename. FastAPI enforces byte, format and page limits. Local storage uses generated names. PyMuPDF extracts text and renders pages in reading order. Pillow checks raster files and applies EXIF orientation. The browser reviews raster previews and downloads the original as an attachment.
2. The background task sends bounded page images and available text to the configured extraction model. OpenRouter uses `nvidia/nemotron-3.5-super-vl:free` by default. The prompt treats document content as untrusted. Requests use structured JSON and no tools. The server recognizes specific unsupported headings in the first PDF text line, clears invoice identifiers from purchase orders, and checks reported evidence against embedded text where possible. Scan classification relies on the model and clerk review. A matched snippet may still be semantically misattributed.
3. Verification recomputes line arithmetic, subtotal and grand total independently using Decimal. Currency precision determines tolerance. An inclusive subtotal has no added tax. Unsupported or incomplete calculation paths display NOT_CHECKED. The tool preserves printed amounts and shows calculated values separately.
4. Duplicate screening checks SHA-256 first, then case and whitespace normalized vendor and invoice identifiers. Punctuation and leading zeroes remain meaningful. Fuzzy candidates require vendor similarity of at least 0.9, identifier similarity of at least 0.85, at least five identifier characters on each side, equal currency and total, and dates within seven days. Candidates link to local records and require a recorded explanation. The screen checks linked status again before approval.
5. The application persists original and reviewed invoice data separately. Amounts serialize as decimal strings. SQLAlchemy models store ordered line snapshots, verification checks, match resolutions and audit events. Mutations require the current revision. SQLite BEGIN IMMEDIATE serializes writes, including approval-time checks. Partial unique indexes prohibit two approved records with the same normalized identity or file hash. No near-match uniqueness constraint is possible with this heuristic. A single process is required because restart recovery marks unfinished workers failed. Network filesystems and multiple replicas are outside the prototype.
6. Approval requires explicit review confirmation and acknowledgment of warnings. Exact or identity duplicates of approved invoices are blocked even after duplicate review. Approved and rejected records are immutable in this workflow. Flagged records retain their status during correction and verification. Audit events record actor labels, revisions, changes and decision reasons. The editable prototype database supports inspection, with no tamper-evidence guarantee.
7. Approved records export as UTF-8 CSV with a header and quoted fields. Columns are vendor_name, invoice_number, invoice_date, due_date, purchase_order_number, currency, subtotal, tax_amount, discount, shipping, additional_charges, grand_total and approved_at. Nullable fields use empty cells. Dates are ISO and approval uses UTC. Text beginning with spreadsheet formula characters is escaped. Numeric columns contain validated decimals. This schema is proposed and has no confirmed council importer.

SQLite simplifies local setup and supports atomic approval in a single prototype process. Straightforward JSON snapshots preserve extracted decimal strings and support comparing revisions. History filtering and fuzzy matching scan local records, acceptable for an assessment-sized dataset. For production, move queries and candidate search to indexed database operations, run processing in a durable worker queue, isolate PDF rendering, use secure object storage and move the audit trail to a separately protected service. Separate worker and database infrastructure would add operations overhead to the current scope.

