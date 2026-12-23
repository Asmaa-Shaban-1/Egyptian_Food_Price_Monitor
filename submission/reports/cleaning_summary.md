# Data Cleaning Summary

## Missing Value Policy

- Missing food prices are preserved as NaN.
- Missing yearly indicators are not fabricated.
- Confirmed Egyptian country codes are filled with EGY.
- Missing reference attributes are not invented.
- Potential outliers are flagged, not deleted.
- Invalid and duplicate rows are saved with reasons.

## Row Reconciliation

| Source | Original | Cleaned | Rejected |
|---|---:|---:|---:|
| FAO | 1482 | 1482 | 0 |
| World Bank | 22 | 22 | 0 |
| Wikipedia | 28 | 27 | 1 |
