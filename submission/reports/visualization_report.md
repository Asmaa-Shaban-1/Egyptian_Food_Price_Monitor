# Data Visualization Report

Project: Egyptian Food Price Monitor

All six figures use pandas plotting on pipeline-computed data. Monthly dates are UTC labels, not daily observation times.

## Figure 1: Food Price Time Series

![Food Price Time Series](figures/01_food_price_time_series.png)

Latest monthly medians (2026-10): Rice (packaged): 39.07 EGP/kg; Rice (unpackaged): 29.71 EGP/kg; Wheat (flour): 24.18 EGP/kg. Missing months are plotted as gaps rather than interpolated prices.

## Figure 2: Unit Standardization Boxplots

![Unit Standardization Boxplots](figures/02_unit_standardization_boxplots.png)

0 observations require numeric unit conversion in these snapshots; standardized labels preserve separate kg, liter and unit groups. The before/after numeric distributions therefore coincide.

## Figure 3: Latest Month YoY Changes

![Latest Month YoY Changes](figures/03_latest_month_yoy.png)

In 2026-10, Potatoes had the highest available YoY change (78.11%), and Eggs the lowest (-19.57%). Each comparison uses the same calendar month one year earlier.

## Figure 4: Missingness Before and After

![Missingness Before and After](figures/04_missingness_before_after.png)

Missing country codes fall from 1482 to 0, using confirmed Egypt provenance. The 30 missing prices (2.02%) are preserved.

## Figure 5: Price Distribution Before and After

![Price Distribution Before and After](figures/05_price_distribution_before_after.png)

Wheat-flour distributions contain 141 available raw prices and 141 standardized prices; their medians are 7.66 and 7.66 EGP/kg respectively. Potential outliers are flagged and retained (27 across the full dataset).

## Figure 6: Merge Match Results

![Merge Match Results](figures/06_merge_match_results.png)

The World Bank join matches 1352 monthly rows and leaves 130 without an economic-year match. Wikipedia matches 0 price rows because all prices are national; its 27 governorates remain a separate reference table.

## Interpretation

Annual economic indicators are attached by year and are not monthly measurements. National food-price series cannot estimate differences between governorates.
