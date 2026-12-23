# Egyptian Food Price Monitor
Project 1 | Data Wrangling | Team of six | Snapshot: 9 December 2026

## 1. Question
How did national retail food prices in Egypt change month by month from January 2015 to October 2026? The dataset compares commodity prices and year-over-year changes with annual inflation and the EGP/USD exchange rate.

## 2. Sources
- [FAO FPMA](https://www.fao.org/giews/food-prices/price-tool/en/): 13 Egyptian national retail commodity series in CSV, with missing prices and country codes. The original exports were supplied manually; `src/asmaa/download_fao.py` adds public API collection and checks equivalence without rewriting them.
- [World Bank API](https://api.worldbank.org/v2/): annual inflation (`FP.CPI.TOTL.ZG`) and EGP/USD exchange rate (`PA.NUS.FCRF`). JSON has nested records, pagination and incomplete recent-year coverage. Saved pages retain their original page-size metadata.
- [Wikipedia: Subdivisions of Egypt](https://en.wikipedia.org/wiki/Subdivisions_of_Egypt): cached HTML governorate table, with multi-level headers, footnotes, name variants and an aggregate total row.

See [source evaluation](reports/source_evaluation.md), [raw manifest](data/raw/MANIFEST.csv) and the FAO download/equivalence reports. All original raw snapshots are preserved byte-for-byte; UTC manifest timestamps for manual exports describe local registration, not a claimed network download.

## 3. How to run
Use Python **3.13** and PowerShell from this folder. No API key is required.
```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 src\pipeline.py --offline
```
The last command verifies raw hashes, runs all 10 stages, stops on failure, and rebuilds the final CSVs, reports and figures. Logs use UTC in `logs/pipeline.log` plus a timestamped archive. The saved release runs without a network or notebook; every generated report can be rebuilt from `data/raw/` and its manifest. Code is divided among six member folders under `src/`, with shared data and reports at the project root. Monthly refresh and retries: [schedule.md](schedule.md).

Open the executed [exploration notebook](notebooks/01_exploration.ipynb) for source profiles, missingness, charts and three traced raw rows. To rerun its cells, install `requirements-notebooks.txt` into the same environment and select that Python kernel in a notebook editor. It reads the shared snapshots and is independent of the production pipeline.

Offline checks: `python src/moaz/test_pagination.py`, `python src/moaz/test_merge_audit.py`, `python src/asmaa/test_download_fao.py`, and `python src/abdelrahman/test_validation.py`. Text/regex/unit/fuzzy tests also run in the pipeline. `test_pagination.py --live` exercises real API paging; `python src/asmaa/download_fao.py --sample 10` displays ten verified FAO observations after collection/cache verification.

## 4. Row counts
Counts refer to parsed observations, not bytes, CSV description/header lines or all HTML tables.

| Source | Parsed raw | Rejected | Retained | Contribution to publication |
|---|---:|---:|---:|---|
| FAO | 1,482 | 0 | 1,482 | 1,482 monthly price records |
| World Bank | 22 | 0 | 22 | 11 country-years after pivoting two indicators |
| Wikipedia | 28 | 1 | 27 | 27 governorates in a separate reference file |

For every source, raw = retained + rejected; validation checks the exact source-key partitions for all three. The Wikipedia rejection is the aggregate Egypt row. Many-to-one joins preserve the FAO rows; source tables are not concatenated. **Final dataset: 1,482 rows, 43 columns, 142 months, 13 commodities**, from 2015-01 through 2026-10. The pivot is 142 rows x 17 columns. Validation: 18/18 checks pass. Evidence: [monthly source trace](reports/monthly_source_trace.csv), [cleaning row trace](reports/cleaning_row_trace.csv) and [economic source trace](reports/economic_source_trace.csv). The economic trace contains 2,964 monthly-indicator slots, including explicit missing-source slots. All merges report keys, cardinality and before/after/match counts in the four `reports/*_merge_audit.csv` files.

## 5. Key cleaning decisions
1. Skip description lines by detecting the actual CSV header; keep source filename and physical source row so every price remains traceable.
2. Fill country code with `EGY` only after the series is confirmed Egyptian; do not infer missing country codes for unknown series.
3. Parse raw dates explicitly as `%m/%d/%Y`, represent them in UTC, and reject invalid/out-of-window dates with a reason. Months are reporting periods, not local event timestamps.
4. Preserve missing prices and annual indicators. No interpolation or forward-fill is used, because it would create observations the sources did not report.
5. Reject invalid/nonpositive available prices and exact duplicate records; write dropped records to `data/rejected/` with `reject_reason` and log the rule.
6. Flag prices outside 1.5 x IQR per series; retain them because a high price can reflect a real shock. Keep retail and wholesale series, commodities and dimensional units separate.
7. Normalize Arabic letters/diacritics, Al-/El- prefixes, punctuation and Governorate suffixes. Fuzzy candidate threshold is 85/100; candidates require review. This release contains only national markets, so there are no local fuzzy decisions to approve.
8. Aggregate with the median per market/month/commodity/price type/unit. YoY compares the same calendar month a year earlier only when both prices exist; cardinality checks prevent joins multiplying observations.

## 6. Figures
All six figures are generated with pandas plotting from pipeline data. Full images and a finding directly under each image are in [visualization notes](reports/visualization_notes.md).

1. [Wheat flour and rice over time](reports/figures/01_food_price_time_series.png): The series cover 2015-01 to 2026-10. The curves show national retail prices in EGP/kg; absent months remain gaps.
2. [Prices before/after unit conversion](reports/figures/02_unit_standardization_boxplots.png): All selected exports already use the target unit for their commodity (0 non-identity conversions). kg, liter and unit groups are shown separately.
3. [Latest month YoY change](reports/figures/03_latest_month_yoy.png): In 2026-10, Potatoes has the highest available change (78.11%) and Eggs the lowest (-19.57%).
4. [Missingness before/after](reports/figures/04_missingness_before_after.png): All 1,482 missing country codes are filled from confirmed Egyptian series labels. The 30 missing prices remain missing.
5. [Price distribution before/after](reports/figures/05_price_distribution_before_after.png): Distributions remain identical because no available price is removed or rescaled; 27 potential outliers are retained and flagged.
6. [Merge matches](reports/figures/06_merge_match_results.png): The economic join matches 1,352 monthly rows and leaves 130 unmatched. All prices are national, so the 27 governorates remain a separate reference.

## 7. Limitations
- Prices are national retail averages; they do not measure governorate-level prices or wholesale prices. Wikipedia supplies a reference, so unmatched national geography is expected.
- Bread and oil are absent from the supplied exports. Do not interpret these 13 available commodities as a complete household basket. Unit-conversion code is tested, but this release needs no numeric conversion.
- Annual economic indicators are repeated by year; this cannot establish monthly inflation or causation. Recent economic gaps and 30 missing prices remain visible.
- Original FAO manual exports are not relabelled as programmatic downloads. Supplementary API evidence and its equivalence results document the independent collection.
- The supplied folder has no semester-long Git history. Genuine contributions from all six members and an instructor-assigned personal parameter must come from the team/course record; no history or approval is invented. No team number was supplied, so the folder uses a descriptive project name.

## 8. Team roles
The six source folders follow the PDF roles. Shared files appear once: Moaz owns World Bank collection in `src/ingestion.py` and `src/merge_audit.py`; Youssef owns the Wikipedia scraper in `src/ingestion.py`. Mariam reviews the fuzzy candidates generated in Youssef's text module. Abdelrahman owns `src/pipeline.py`. These are working responsibilities; every member must understand the whole pipeline.

| Member | Student ID | Role | Owned files |
|---|---|---|---|
| Asmaa Mohamed Helmy Shaaban | 931230062 | Files and profiling | src/asmaa/discovery.py<br>src/asmaa/profiling.py<br>src/asmaa/download_fao.py<br>src/asmaa/test_download_fao.py<br>notebooks/01_exploration.ipynb<br>data/raw/MANIFEST.csv |
| Moaz Riyad Ismail | 931230313 | API and integration | src/ingestion.py (World Bank)<br>src/moaz/integration.py<br>src/merge_audit.py<br>src/moaz/test_pagination.py<br>src/moaz/test_merge_audit.py |
| Youssef Ashraf Samir Mohamed | 931250618 | Scraping and text | src/ingestion.py (Wikipedia)<br>src/youssef/text_processing.py |
| Mariam Taha Abdel Aaty Metwally | 931230300 | Cleaning | src/mariam/cleaning.py<br>reports/cleaning_changelog.csv<br>data/rejected/ |
| Doha Mohamed Ibrahim Ibrahim | 931250568 | Dates and transformation | src/doha/transformation.py<br>src/doha/visualization.py<br>reports/figures/ |
| Abdelrahman Ezat Hassan | 931230162 | Validation and publishing | src/abdelrahman/validation.py<br>src/abdelrahman/test_validation.py<br>src/abdelrahman/publishing.py<br>src/pipeline.py<br>config.yaml<br>requirements*.txt<br>README.md<br>schedule.md |

Names and IDs are also supplied in UTF-8 [team.csv](team.csv). The required defense questions are on page 4 of the course PDF; answers must be demonstrated in the team's code.
