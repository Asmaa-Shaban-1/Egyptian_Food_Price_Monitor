# Source Evaluation Report

Project: Egyptian Food Price Monitor

This report evaluates the three data sources used in the project.

## FAO

- **Source Name:** Food Price Monitoring and Analysis
- **Source Type:** Downloadable File
- **Source URL:** https://www.fao.org/giews/food-prices/price-tool/en/
- **Data:** Monthly food prices in Egypt

- **Why chosen:** Chosen for official commodity-level monthly prices and original export evidence. The original CSVs were exported manually; the supplementary public API collector verifies their values independently.

### Evaluation Criteria

- **Reliability:** High
  - Official FAO food price data source
- **Readability:** Medium
  - Description rows and different data formats
- **Cleanliness:** Medium
  - Missing months and different measurement units
- **Longevity:** Medium
  - Availability depends on continued data exports

### Known Issues

- Description rows above the data
- Different measurement units
- Missing months
- Different markets and price types

---

## World Bank

- **Source Name:** World Bank Indicators API
- **Source Type:** API
- **Source URL:** https://api.worldbank.org/v2/
- **Data:** Inflation and exchange rate indicators

- **Why chosen:** Chosen for official annual inflation and exchange-rate indicators, country/year keys, and a public API with pagination.

### Evaluation Criteria

- **Reliability:** High
  - Official World Bank indicators
- **Readability:** Medium
  - Nested JSON responses and pagination
- **Cleanliness:** Medium
  - Missing values in recent years
- **Longevity:** High
  - Established public indicators API

### Known Issues

- Paginated results
- Nested response values
- Missing values in recent years

---

## Wikipedia

- **Source Name:** Subdivisions of Egypt
- **Source Type:** Web Scraping
- **Source URL:** https://en.wikipedia.org/wiki/Subdivisions_of_Egypt
- **Data:** Egyptian governorates and population

- **Why chosen:** Chosen for a public, cacheable governorate table with names and population attributes that can be normalized. It is a reference, not evidence of local food prices.

### Evaluation Criteria

- **Reliability:** Medium
  - Community-maintained reference source
- **Readability:** Medium
  - HTML tables with footnotes and formatting
- **Cleanliness:** Medium
  - Footnotes, commas and inconsistent names
- **Longevity:** Medium
  - Public page may change its structure

### Known Issues

- Footnote markers
- Population values contain commas
- Different governorate name spellings

---

