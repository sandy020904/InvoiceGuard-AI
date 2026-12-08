# Live invoice verification

UTC run 2026-12-08T10:05:12.966186+00:00. Provider OpenRouter. Model nvidia/nemotron-3.5-super-vl:free.

Only successfully returned extractions contribute to aggregate metrics.
Exact and normalized denominators include all listed expected fields, including nulls, and expected row fields.
Numeric denominator includes explicitly printed numeric fields. Line completeness counts expected descriptions matched once.
Issue and duplicate denominators count listed expected positive findings. Each row records extra findings separately.

Targeted run. Duplicate comparisons use only the selected cases in manifest order.

## T12 · T12-adjustments.pdf · PASS

Discount and shipping
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues []. Expected duplicates [].
Observed duplicates []. Latency 27.118 seconds.
Every approval requires review.

## T15 · T15-ambiguous-currency.pdf · PASS

Dollar symbol with no explicit currency
Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.
Expected issues ['required:currency:FAIL']. Expected duplicates [].
Observed duplicates []. Latency 15.997 seconds.
Every approval requires review. Resolve fixture warnings or blockers.
