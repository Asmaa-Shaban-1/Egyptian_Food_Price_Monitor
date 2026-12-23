# Data Transformation Report

## Date Transformation

- First month: 2015-01
- Last month: 2026-10
- Unique observed months: 142

## Monthly Aggregation

- Input records: 1482
- Aggregated records: 1482
- Monthly prices calculated using median.
- Retail and wholesale remain separate.
- Commodity units remain separate.
- Missing prices are preserved.
- Original source records remain traceable.

## Year-over-Year Change

- Compare the same calendar month in consecutive years.
- Missing historical prices are not replaced with invented values.
- Available YoY calculations: 1293
- Unavailable YoY calculations: 189
- Latest month: 2026-10

## Reshaping

- Pivot rows: 142
- Pivot columns: 17
- World Bank yearly rows: 11

## Merge Audit

[Transformation merge audit](transformation_merge_audit.csv) records source-to-monthly trace matching and calendar-aligned YoY matching, including key cardinality, all match categories and rows before/after.
