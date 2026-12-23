# Data Validation Report

Project: Egyptian Food Price Monitor

## Dataset Summary

- Rows: 1482
- Columns: 43
- Total validation checks: 18
- Passed checks: 18
- Failed checks: 0

## Validation Results

| Check | Status | Failing Rows |
|---|---|---:|
| 01 - Unique Monthly IDs | PASSED | 0 |
| 02 - Unique Business Keys | PASSED | 0 |
| 03 - Valid Country Code | PASSED | 0 |
| 04 - Valid Monthly Dates | PASSED | 0 |
| 05 - Dates Within Configured Range | PASSED | 0 |
| 06 - Positive Available Food Prices | PASSED | 0 |
| 07 - Valid Price Types | PASSED | 0 |
| 08 - Valid Currency | PASSED | 0 |
| 09 - Consistent Commodity Units | PASSED | 0 |
| 10 - Valid Geographic Classification | PASSED | 0 |
| 11 - Valid Governorate Names | PASSED | 0 |
| 12 - Positive Available Exchange Rates | PASSED | 0 |
| 13 - Correct Missing Price Flags | PASSED | 0 |
| 14 - Correct YoY Calculations | PASSED | 0 |
| 15 - Row Count Reconciliation | PASSED | 0 |
| 16 - Source Traceability | PASSED | 0 |
| 17 - Economic Indicators Consistency | PASSED | 0 |
| 18 - Raw Files SHA256 Verification | PASSED | 0 |

## Known Data Limitations

- Missing food prices are preserved.
- Potential outliers are flagged, not deleted.
- Annual economic indicators may be unavailable for recent years.
- National prices are not attributed to individual governorates.

## Final Status

PASSED

## Validation Merge Audit

[Validation merge audit](validation_merge_audit.csv) records the independently recomputed previous-year and economic-reference joins, with declared cardinality, match counts and input/output row counts.
