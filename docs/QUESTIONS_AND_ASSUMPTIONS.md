# Questions & Assumptions

## Questions proposed for the council

| Area | Questions |
| --- | --- |
| Inbound documents | What file formats, page counts, scan qualities and languages are typical? How are credit notes and documents containing multiple invoices handled? |
| Accounting rules | Which currencies and tax systems are used? Are line amounts and subtotals usually tax-inclusive or exclusive? Which rounding rules apply? |
| Review policy | Which fields are mandatory? Are purchase order numbers mandatory for all suppliers? Who may approve, reject or override a duplicate, and are multiple approval levels required? |
| Duplicate prevention | What is the existing duplicate check? Is historical invoice and payment data available? What should happen when a probable match is found? |
| Integration | Which payment system receives the data? What fields, CSV dialect and approval identifiers does it expect? |
| Privacy | Are external AI providers permitted? What residency, access and data retention rules apply? |
| Operations | What volume, peak concurrency and latency are acceptable? How should failed extractions and system interruptions be handled? |

## Questions actually sent and answers received

No evidence of questions sent or customer answers was provided. The table above is a proposed discovery agenda.

## Working assumptions and consequences

| Assumption | Impact if incorrect |
| --- | --- |
| English-language standard supplier invoices, one invoice per PDF, PNG or JPEG. Initial limits are 15 MB and 10 PDF pages. | Other languages, larger batches and credit notes need explicit handling and more representative test material. |
| Approvals require the source to be classified as a standard supplier invoice. Purchase orders, receipts, credit notes and unclassified documents can be reviewed and rejected or flagged. | A misclassified invoice needs triage outside the normal correction flow. The council would need to define escalation and reclassification authority. |
| Vendor, invoice number, invoice date, ISO currency, grand total and line items are required. Due date and purchase order are optional. | The council may need supplier-specific exceptions or mandatory PO matching. |
| Dates accepted in ISO format during review. Future dates more than seven days ahead warrant review. | Locale and billing-cycle rules may require a configurable policy. |
| One minor unit of rounding tolerance. Explicit tax layout governs total computation. Blank optional discounts and charges are treated as zero only during an otherwise comparable calculation. | Tax and adjustment policies may require an explicit unknown vs absent field or per-line adjustments and rounding. |
| Multiple currencies are accepted with no conversion. An ambiguous currency requires resolution. | Consolidated reporting or settlement may need exchange-rate sources and currency normalization rules. |
| One clerk works in a synthetic local or credential-gated demo. Human review is mandatory. Approved means ready for downstream processing. | Multiple clerk roles and production authorization need access control and approval segregation. |
| Duplicates are evaluated against local records. Exact hashes and normalized identities are blocked once a matching record is approved. | Prior receipts and payments require historical import or council payment-system integration. |
| No actual payment system integration. CSV is a proposed handoff. | The council may require a different format, data mapping, and an import reconciliation process. |
| The demo sends fictional page images and available text to OpenRouter using `nvidia/nemotron-3.5-super-vl:free`. Private documents require explicit authorization before external processing. | The council would need to confirm its provider, retention, privacy and residency requirements. |

This scope exercises the upload-to-review workflow with synthetic examples and leaves council-specific policy decisions open.

