# Verification log

## Environment and methodology

Final checks ran on 2026-12-08 on Windows with Python 3.11.8, Node.js 22.21.0, SQLite and Edge via Playwright 1.58.2. The live provider was OpenRouter with the exact free model `nvidia/nemotron-3.5-super-vl:free`. The [synthetic fixture manifest](../sample_invoices/manifest.json) specifies printed values, expected lines, positive validation findings, duplicate relationships and manual review notes. Live tests sent rendered page images and available embedded text. Deterministic tests used independently specified fixture values. The browser workflow injected an explicit test provider.

## Automated checks

| Check | Observed result |
| --- | --- |
| Backend Pytest | 50 passed. Includes incorrect PO classification, unsupported and unknown types, direct approval and reclassification attempts, and approval of an older record with stale checks. |
| Frontend Vitest | 5 passed. |
| Production frontend build | TypeScript check and Vite bundle passed. |
| Edge and Playwright | 1 passed with the test provider. Verified upload, correction, approval and exact duplicate detection. The [earlier local recording](LOCAL_DEMO.webm) also uses the test provider. |
| Secrets and file scope | Checked project-scoped Git ignore behavior for `.env`, environment variants, databases, uploads and generated local runs. The project has no dedicated Git checkout here. The staged diff in the candidate repository still needs review. |

## Live extraction results

| OpenRouter run (UTC) | Returned | Case passes | Exact fields | Normalized fields | Numeric fields | Lines | Expected issues | Expected duplicates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Original](verification/openrouter-baseline/REPORT.md), 09:42 | 15/15 | 13/15 | 418/420 | 418/420 | 181/182 | 30/30 | 6/6 | 6/6 |
| [T03 and T10 retest](verification/openrouter-targeted-retest/REPORT.md), 09:58 | 2/2 | 2/2 | 56/56 | 56/56 | 24/24 | 4/4 | 1/1 | 0/0 |
| [Full rerun](verification/openrouter-full-rerun/REPORT.md), 09:59 | 14/15 | 12/15 | 390/392 | 390/392 | 168/168 | 28/28 | 5/6 | 6/6 |
| [T12 and T15 follow-up](verification/openrouter-followup-retest/REPORT.md), 10:05 | 2/2 | 2/2 | 56/56 | 56/56 | 26/26 | 4/4 | 1/1 | 0/0 |

The detailed [original JSON](verification/openrouter-baseline/results.json), [targeted retest JSON](verification/openrouter-targeted-retest/results.json), [full rerun JSON](verification/openrouter-full-rerun/results.json) and [follow-up retest JSON](verification/openrouter-followup-retest/results.json) give expected and observed fields and lines, discrepancies, checks, duplicate findings and review notes for each sample. The evidence copies preserve the recorded content of the fictional runs. The app and benchmark share document-type normalization, and retests include the pre-normalization provider result when that normalization changes it.

Exact and normalized denominators include all expected fixture fields and expected row fields, including null values. Numeric denominators count explicitly printed numeric fields. Line completeness counts expected descriptions matched once. Validation and duplicate denominators count expected positive findings. Cases also fail for unexpected findings or non-normalized field discrepancies. Transport and API failures are counted as case failures and excluded from field denominators. The targeted run compares duplicates only among its selected cases, which have no expected duplicate relationships.

OpenRouter requests were sequential and spaced at least four seconds apart. An initial targeted attempt encountered a T03 transport error and then halted at a local validation wiring error after T10 returned. That attempt wrote no complete benchmark result. The validation wiring was fixed before the recorded targeted retest.

### Original failures and fixes

| Case | Original observed result | Change | Targeted retest |
| --- | --- | --- | --- |
| `T03-messy.jpg` | `amount_due=null` despite a printed GBP 120.00. The image is rotated and low contrast and has no embedded text. | The prompt now asks the model to inspect the totals area for a distinct printed Amount due, Balance due or Total due. Missing or unreadable values stay null. There is no copy or calculation from Grand total. | `120.00` with an AI-reported “Amount due: 120.00” snippet on page 1. Compare the raster source during review. |
| `T10-purchase-order.pdf` | The model classified it as a purchase order and repeated `DEMO-PO-11` in both the invoice-number and PO-number fields. The type check was blocking in the benchmark, but ordinary review could previously relabel the type. | The prompt separates the identifiers. The server recognizes exact unsupported headings in embedded first-page text, clears the invoice number and related evidence on purchase orders, and checks the stored source classification when approving. Invoice identity matching excludes unsupported types. Exact-byte matching remains active. | Purchase order with `purchase_order_number=DEMO-PO-11` and `invoice_number=null`. The document-type blocker remained active. |

### Full rerun findings

- `T03-messy.jpg` passed again with the printed `120.00` amount due and an AI-reported source snippet.
- `T10-purchase-order.pdf` kept the PO number in the right field, left the invoice number blank, and remained blocked. The model left the date null. The fixture expects `2026-04-15` from the printed “Document date” in the invoice-date field, so the case remained a benchmark failure.
- `T12-adjustments.pdf` returned no extraction after an OpenRouter transport error. It contributes no comparison fields to this run.
- `T15-ambiguous-currency.pdf` returned USD for an ambiguous dollar symbol, which bypassed the missing-currency check because USD is a valid ISO code. The reviewer must verify the currency against the original. The benchmark records the mismatch and the missing blocker.

The separate T12 and T15 follow-up returned both extractions and passed both cases. T15 left the currency null and the missing-currency check blocked approval. The different observations demonstrate provider variability. The full-run results retain the original failures.

### Historical Gemini diagnostics

On 2026-12-07 an earlier 15-case Gemini request run returned zero extractions. T01 diagnostic requests encountered HTTP 402 and later HTTP 403 with billing-related messages. Those calls produced no field accuracy measurements. Their local run remains under `verification_runs/20261207T172126437169Z/`. Gemini remains an optional provider and its transport tests use mocks.

## Approval and access review

- An approval requires explicit confirmation, a current record revision and fresh source, arithmetic and duplicate checks in a write transaction. Tests cover an older relabeled unsupported source, stale edits, resolved duplicates matching an approved invoice and concurrent approval attempts. SQLite uniqueness constraints back approved file hashes and vendor/invoice identities.
- Invoice previews and originals are behind the production demo credential gate. The upload path checks file type, size and page limits, assigns server-generated filenames and rasterizes previews. Original downloads use attachment disposition. Record downloads and previews reject stored paths outside the upload directory and symlinks.
- Duplicate findings use the current local store. Exact hashes can match any upload, while invoice identity and near matching use standard invoices. Internal duplicate resolution does not override an approved exact or identity match.

The dataset is fictional. Scan-only document classification depends on model output and clerk review. A supported-looking model value can pass format checks when the source is ambiguous, as T15 demonstrated. Shared demo credentials, SQLite, free-tier availability, and local duplicate history limit production use. Hosted deployment has not been verified.
