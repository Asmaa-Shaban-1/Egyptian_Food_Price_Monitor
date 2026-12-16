# Data Quality Report

Project: Egyptian Food Price Monitor

This report profiles the data before cleaning. No raw files have been modified.

## FAO

- Rows: 1482
- Columns: 6
- Duplicate rows: 0
- Duplicate keys: 0
- Total missing values: 1512

### Column Profile

```text
                  Data Type  Missing Values  Missing Percentage  Unique Values
Date                    str               0                0.00            142
iso3_country_code   float64            1482              100.00              0
source_row            int64               0                0.00            142
series_name             str               0                0.00             13
price               float64              30                2.02            990
source_file             str               0                0.00             13
```

## World Bank

- Rows: 22
- Columns: 8
- Duplicate rows: 0
- Duplicate keys: 0
- Total missing values: 0

### Column Profile

```text
                    Data Type  Missing Values  Missing Percentage  Unique Values
country                   str               0                 0.0              1
country_code              str               0                 0.0              1
indicator                 str               0                 0.0              2
indicator_code            str               0                 0.0              2
year                      str               0                 0.0             11
value                 float64               0                 0.0             22
source_file               str               0                 0.0              2
source_record_index     int64               0                 0.0             11
```

## Wikipedia

- Rows: 28
- Columns: 11
- Duplicate rows: 0
- Duplicate keys: 0
- Total missing values: 1

### Column Profile

```text
                                                                                     Data Type  Missing Values  Missing Percentage  Unique Values
Governorates[25][26] Name Name                                                             str               0                0.00             28
Governorates[25][26] Area km2                                                            int64               0                0.00             28
Governorates[25][26] Area sq mi                                                          int64               0                0.00             28
Governorates[25][26] Population (Nov. 2023 estimate) Population (Nov. 2023 estimate)     int64               0                0.00             28
Governorates[25][26] Density (Nov. 2023) per km2                                       float64               0                0.00             26
Governorates[25][26] Density (Nov. 2023) per sq mi                                     float64               0                0.00             26
Governorates[25][26] Capital Capital                                                       str               0                0.00             27
Governorates[25][26] Economic Region Economic Region                                       str               1                3.57              7
source_file                                                                                str               0                0.00              1
source_table                                                                             int64               0                0.00              1
source_row                                                                               int64               0                0.00             28
```

## Profiling figures

![fao missingness](figures/profile_fao_missing.png)

![world_bank missingness](figures/profile_world_bank_missing.png)

![wikipedia missingness](figures/profile_wikipedia_missing.png)

## FAO Price Statistics

```text
                                                            count  minimum  maximum    mean  median     std
series_name                                                                                                
Egypt, RETAIL, National Average, Bananas, EGP/Kg               69    10.03    40.70   21.49   15.95   10.23
Egypt, RETAIL, National Average, Beef meat, EGP/Kg            132    82.40   453.04  222.08  148.99  123.48
Egypt, RETAIL, National Average, Chicken, EGP/1 unit          117    43.00   150.53   79.78   50.00   40.82
Egypt, RETAIL, National Average, Eggs, EGP/1 unit              69     1.56     6.03    3.91    4.08    1.53
Egypt, RETAIL, National Average, Milk, EGP/Liter              118     9.75    36.38   19.98   14.71    8.55
Egypt, RETAIL, National Average, Onions, EGP/Kg                57     4.12    35.85   15.77   15.40    7.51
Egypt, RETAIL, National Average, Potatoes, EGP/Kg             140     2.30    26.29    9.61    8.27    5.33
Egypt, RETAIL, National Average, Rice (packaged), EGP/Kg      118    10.25    41.89   24.01   17.28   11.03
Egypt, RETAIL, National Average, Rice (unpackaged), EGP/Kg    141     3.90    33.60   15.35    9.96    9.55
Egypt, RETAIL, National Average, Sugar, EGP/Kg                141     5.00    46.10   20.62   14.01   13.05
Egypt, RETAIL, National Average, Tomatoes, EGP/Kg             140     2.50    33.70    8.48    6.85    5.87
Egypt, RETAIL, National Average, Wheat (flour), EGP/Kg        141     3.93    26.65   11.93    7.66    7.41
Egypt, RETAIL, National Average, Wheat, EGP/Kg                 69     7.03    29.64   20.73   23.25    7.96
```

- Invalid numeric prices: 0
- Non-positive prices: 0
- Invalid dates: 0

## Potential Outliers (IQR)

```text
                                               series_name      Q1       Q3      IQR  lower_bound  upper_bound  outlier_count
          Egypt, RETAIL, National Average, Bananas, EGP/Kg  13.500  31.1500  17.6500    -12.97500     57.62500              0
        Egypt, RETAIL, National Average, Beef meat, EGP/Kg 135.180 349.4700 214.2900   -186.25500    670.90500              0
      Egypt, RETAIL, National Average, Chicken, EGP/1 unit  46.850 129.5700  82.7200    -77.23000    253.65000              0
         Egypt, RETAIL, National Average, Eggs, EGP/1 unit   2.270   5.0500   2.7800     -1.90000      9.22000              0
          Egypt, RETAIL, National Average, Milk, EGP/Liter  14.000  29.9700  15.9700     -9.95500     53.92500              0
           Egypt, RETAIL, National Average, Onions, EGP/Kg  13.180  19.4300   6.2500      3.80500     28.80500              5
         Egypt, RETAIL, National Average, Potatoes, EGP/Kg   5.975  11.7225   5.7475     -2.64625     20.34375              9
  Egypt, RETAIL, National Average, Rice (packaged), EGP/Kg  16.270  37.9625  21.6925    -16.26875     70.50125              0
Egypt, RETAIL, National Average, Rice (unpackaged), EGP/Kg   7.800  28.0900  20.2900    -22.63500     58.52500              0
            Egypt, RETAIL, National Average, Sugar, EGP/Kg  13.920  38.9900  25.0700    -23.68500     76.59500              0
         Egypt, RETAIL, National Average, Tomatoes, EGP/Kg   4.635   9.1825   4.5475     -2.18625     16.00375             13
    Egypt, RETAIL, National Average, Wheat (flour), EGP/Kg   6.670  19.9200  13.2500    -13.20500     39.79500              0
            Egypt, RETAIL, National Average, Wheat, EGP/Kg  12.560  27.2100  14.6500     -9.41500     49.18500              0
```

Potential outliers are flagged for review, not automatically deleted. High prices may represent genuine inflation or price shocks.
