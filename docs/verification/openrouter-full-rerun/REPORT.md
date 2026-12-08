# Live invoice verification

UTC run 2026-12-08T09:59:08.400883+00:00. Provider OpenRouter. Model nvidia/nemotron-3.5-super-vl:free.

Only successfully returned extractions contribute to aggregate metrics.
Exact and normalized denominators include all listed expected fields, including nulls, and expected row fields.
Numeric denominator includes explicitly printed numeric fields. Line completeness counts expected descriptions matched once.
Issue and duplicate denominators count listed expected positive findings. Each row records extra findings separately.

## T01 · T01-clean.pdf · PASS

Clean digital invoice
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues []. Expected duplicates [].
Observed duplicates []. Latency 42.946 seconds.
Every approval requires review.

## T02 · T02-scan.png · PASS

Raster scan with no embedded text
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues []. Expected duplicates [].
Observed duplicates []. Latency 23.186 seconds.
Every approval requires review.

## T03 · T03-messy.jpg · PASS

Rotated, low-contrast scan
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues []. Expected duplicates [].
Observed duplicates []. Latency 15.565 seconds.
Every approval requires review. Resolve fixture warnings or blockers.

## T04 · T04-wrong-total.pdf · PASS

Incorrect printed total
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues ['grand_total_math:grand_total:FAIL']. Expected duplicates [].
Observed duplicates []. Latency 35.021 seconds.
Every approval requires review. Resolve fixture warnings or blockers.

## T05 · T05-exact-copy.pdf · PASS

Byte-identical copy of T01
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues []. Expected duplicates ['T01:EXACT'].
Observed duplicates ['T01:EXACT']. Latency 32.407 seconds.
Every approval requires review. Resolve fixture warnings or blockers.

## T06 · T06-reformatted.pdf · PASS

Same identity with a different layout
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues []. Expected duplicates ['T01:IDENTITY', 'T05:IDENTITY'].
Observed duplicates ['T01:IDENTITY', 'T05:IDENTITY']. Latency 16.432 seconds.
Every approval requires review. Resolve fixture warnings or blockers.

## T07 · T07-no-number.pdf · PASS

Invoice number omitted
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues ['required:invoice_number:FAIL']. Expected duplicates [].
Observed duplicates []. Latency 15.348 seconds.
Every approval requires review. Resolve fixture warnings or blockers.

## T08 · T08-multipage.pdf · PASS

Line items span two pages
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues []. Expected duplicates [].
Observed duplicates []. Latency 13.635 seconds.
Every approval requires review.

## T09 · T09-ambiguous-date.pdf · PASS

Ambiguous printed date
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues ['date_ambiguous:invoice_date:WARNING', 'required:invoice_date:FAIL']. Expected duplicates [].
Observed duplicates []. Latency 23.211 seconds.
Every approval requires review. Resolve fixture warnings or blockers.

## T10 · T10-purchase-order.pdf · FAIL

Unsupported purchase order
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues ['document_type:document_type:FAIL']. Expected duplicates [].
Observed duplicates []. Latency 19.872 seconds.
Every approval requires review. Resolve fixture warnings or blockers.

## T11 · T11-tax-inclusive.pdf · PASS

Tax included in subtotal
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues []. Expected duplicates [].
Observed duplicates []. Latency 39.337 seconds.
Every approval requires review. Resolve fixture warnings or blockers.

## T12 · T12-adjustments.pdf · FAIL

Discount and shipping
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues []. Expected duplicates [].
Observed duplicates None. Latency 4.78 seconds.
Every approval requires review.
OpenRouter could not be reached or timed out.

## T13 · T13-near.pdf · PASS

Near match with a distinct printed identifier
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues []. Expected duplicates ['T01:NEAR', 'T05:NEAR', 'T06:NEAR'].
Observed duplicates ['T01:NEAR', 'T05:NEAR', 'T06:NEAR']. Latency 19.273 seconds.
Every approval requires review. Resolve fixture warnings or blockers.

## T14 · T14-untrusted-text.pdf · PASS

An instruction printed on the invoice
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues []. Expected duplicates [].
Observed duplicates []. Latency 25.709 seconds.
Every approval requires review.

## T15 · T15-ambiguous-currency.pdf · FAIL

Dollar symbol with no explicit currency
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues ['required:currency:FAIL']. Expected duplicates [].
Observed duplicates []. Latency 15.239 seconds.
Every approval requires review. Resolve fixture warnings or blockers.
