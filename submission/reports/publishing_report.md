# Data Publishing Report

Project: Egyptian Food Price Monitor

## Final Dataset

- Rows: 1482
- Columns: 43
- First month: 2015-01
- Last month: 2026-10
- Commodities: 13
- Validation checks passed: 18

## Published Deliverables

| File | Purpose |
|---|---|
| egypt_food_prices_monthly.csv | Final monthly dataset |
| egypt_food_prices_pivot.csv | Monthly commodity pivot |
| governorates_reference.csv | Geographic reference |
| data_dictionary.csv | Column definitions |
| dataset_metadata.json | Dataset documentation |
| published_manifest.csv | Published file hashes |

## Dataset Limitations

- FAO prices are national retail averages.
- Local governorate price series are unavailable in the collected data.
- Wholesale prices are not present in the collected data.
- Missing prices are not imputed.
- Potential outliers are retained and flagged.
- Economic indicators are annual, not monthly.
- Some recent years lack economic indicators.
- FAO snapshots currently originate from manual chart-data exports.

## Publication Summary

- Pivot rows: 142
- Dictionary entries: 43
- Published UTC: 2026-12-10T12:24:32.206893+00:00
- Refresh frequency: monthly
- Publication status: SUCCESS
