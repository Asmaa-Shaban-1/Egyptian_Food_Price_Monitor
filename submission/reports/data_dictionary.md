# Data Dictionary

Project: Egyptian Food Price Monitor

| Column | Type | Description | Source | Unit |
|---|---|---|---|---|
| monthly_id | str | Unique identifier for each monthly price record. | Derived from FAO | Not applicable |
| iso3_country_code | str | ISO alpha-3 country code. EGY represents Egypt. | FAO | Not applicable |
| country | str | Country name. | FAO | Not applicable |
| month | str | Observation month in YYYY-MM format. | FAO | Not applicable |
| year | int64 | Calendar year of the monthly observation. | FAO | Not applicable |
| month_number | int64 | Calendar month number from 1 to 12. | FAO | Not applicable |
| market_normalized | str | Standardized market name. National represents Egypt-wide prices. | FAO | Not applicable |
| commodity | str | Original food commodity name. | FAO | Not applicable |
| price_type | str | Price category: RETAIL or WHOLESALE. | FAO | Not applicable |
| currency | str | Currency code. EGP represents Egyptian pounds. | FAO | Not applicable |
| standard_unit | str | Standardized measurement unit: kg, liter or unit. | FAO | Not applicable |
| median_price | float64 | Median available standardized food price for the month. | Derived from FAO | EGP per standard_unit |
| mean_price | float64 | Arithmetic mean of available standardized monthly prices. | Derived from FAO | EGP per standard_unit |
| min_price | float64 | Minimum available standardized price within the monthly group. | Derived from FAO | EGP per standard_unit |
| max_price | float64 | Maximum available standardized price within the monthly group. | Derived from FAO | EGP per standard_unit |
| observation_count | int64 | Total original observations contributing to the monthly group. | Derived from FAO | Count |
| valid_price_count | int64 | Number of non-missing valid price observations. | Derived from FAO | Count |
| outlier_count | int64 | Number of observations flagged as potential IQR outliers. | Derived from FAO | Count |
| missing_price_count | int64 | Number of missing price observations in the monthly group. | Derived from FAO | Count |
| is_missing_price | bool | True when no valid monthly median price is available. | Derived from FAO | Not applicable |
| has_outlier | bool | True when the monthly group contains a potential outlier. | Derived from FAO | Not applicable |
| previous_year_price | float64 | Median price for the same commodity and calendar month one year earlier. | Derived from FAO | EGP per standard_unit |
| previous_year_monthly_id | str | Identifier of the corresponding previous-year monthly record. | Derived from FAO | Not applicable |
| yoy_change_pct | float64 | Percentage price change compared with the same month in the previous year. | Derived from FAO | Percent |
| exchange_rate_egp_per_usd | float64 | World Bank annual official exchange rate in EGP per USD. | World Bank / Integration | EGP/USD |
| inflation_pct | float64 | World Bank annual consumer price inflation percentage. | World Bank / Integration | Percent |
| economic_merge_status | str | Result of joining monthly prices with annual economic indicators. | World Bank / Integration | Not applicable |
| economic_data_available | bool | True when both annual inflation and exchange rate are available. | World Bank / Integration | Not applicable |
| governorate | str | Matched governorate name or national classification. | FAO / Wikipedia / Integration | Not applicable |
| match_method | str | Method used to match the market with its geographic classification. | FAO / Wikipedia / Integration | Not applicable |
| similarity_score | float64 | Text similarity score from 0 to 100, when applicable. | FAO / Wikipedia / Integration | Score from 0 to 100 |
| market_merge_status | str | Result of joining monthly prices with the market mapping table. | FAO / Wikipedia / Integration | Not applicable |
| governorate_population | float64 | Governorate population estimate from the geographic reference. | Wikipedia | Persons |
| governorate_area_km2 | float64 | Governorate area in square kilometers. | Wikipedia | km2 |
| governorate_capital | float64 | Administrative capital of the governorate. | Wikipedia | Not applicable |
| economic_region | float64 | Economic region associated with the governorate. | Wikipedia | Not applicable |
| geo_source_file | float64 | Original cached geographic source filename. | Wikipedia | Not applicable |
| geo_source_table | float64 | Source HTML table identifier. | Wikipedia | Not applicable |
| geo_source_row | float64 | Original geographic reference row identifier. | Wikipedia | Not applicable |
| geographic_merge_status | str | Geographic join result, including national_not_applicable. | FAO / Wikipedia / Integration | Not applicable |
| geographic_level | str | Geographic observation level: national or governorate. | FAO / Wikipedia / Integration | Not applicable |
| economic_indicator_frequency | str | Frequency of economic indicators, which is annual. | World Bank / Integration | Not applicable |
| population_reference_year | float64 | Reference year of governorate population estimates. | Wikipedia | Not applicable |
