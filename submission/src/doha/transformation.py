
# =====================================================
# PROJECT: Egyptian Food Price Monitor
# STAGE 6: DATA TRANSFORMATION
# =====================================================

import json
import sys
from pathlib import Path

import pandas as pd
import yaml


# =====================================================
# 1. LOAD CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(BASE_DIR / "src"))
from merge_audit import MergeAudit

with open(BASE_DIR / "config.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

INTERIM_DIR = BASE_DIR / config["paths"]["interim"]

REPORTS_DIR = BASE_DIR / config["paths"]["reports"]

merge_audit = MergeAudit(REPORTS_DIR / "transformation_merge_audit.csv", "Transformation")

for folder in [INTERIM_DIR, REPORTS_DIR]:
    folder.mkdir(parents=True, exist_ok=True)


# =====================================================
# 2. LOAD PROCESSED DATA
# =====================================================

def load_data():

    print("\nLoading text-processed FAO data...")

    df = pd.read_csv(
        INTERIM_DIR / "fao_text_processed.csv"
    )

    print("Input rows:", len(df))

    print("Input columns:", len(df.columns))

    return df


# =====================================================
# 3. DATE TRANSFORMATION
# =====================================================

def transform_dates(df):

    df = df.copy()

    df["Date"] = pd.to_datetime(
        df["Date"],
        utc=True,
        errors="coerce"
    )

    if df["Date"].isna().any():

        raise ValueError(
            "Invalid dates found after cleaning."
        )

    # Extract year and month

    df["year"] = df["Date"].dt.year

    df["month_number"] = df["Date"].dt.month

    df["month_name"] = df["Date"].dt.month_name()

    df["month"] = df["Date"].dt.strftime("%Y-%m")

    print("\nDate transformation completed.")

    print("First month:", df["month"].min())

    print("Last month:", df["month"].max())

    print("Unique months:", df["month"].nunique())

    return df


# =====================================================
# 4. MONTHLY PRICE AGGREGATION
# =====================================================

def aggregate_monthly_prices(df):

    print("\n" + "=" * 60)
    print("MONTHLY PRICE AGGREGATION")
    print("=" * 60)

    group_columns = [

        "iso3_country_code",

        "country",

        "month",

        "year",

        "month_number",

        "market_normalized",

        "commodity",

        "price_type",

        "currency",

        "standard_unit"

    ]

    monthly = df.groupby(

        group_columns,

        as_index=False,

        dropna=False

    ).agg(

        median_price=("standard_price", "median"),

        mean_price=("standard_price", "mean"),

        min_price=("standard_price", "min"),

        max_price=("standard_price", "max"),

        observation_count=("standard_price", "size"),

        valid_price_count=("standard_price", "count"),

        outlier_count=("is_outlier", "sum")

    )

    monthly["missing_price_count"] = (

        monthly["observation_count"]

        - monthly["valid_price_count"]

    )

    monthly["is_missing_price"] = (

        monthly["median_price"].isna()

    )

    monthly["has_outlier"] = (

        monthly["outlier_count"] > 0

    )

    monthly = monthly.sort_values(

        ["commodity", "price_type", "month"]

    ).reset_index(drop=True)

    # Generate unique monthly row IDs

    monthly.insert(

        0,

        "monthly_id",

        [

            f"MONTHLY_{i:05d}"

            for i in range(1, len(monthly) + 1)

        ]

    )

    print("Original records:", len(df))

    print("Monthly records:", len(monthly))

    print(
        "Total observations:",
        monthly["observation_count"].sum()
    )

    print(
        "Missing monthly prices:",
        monthly["median_price"].isna().sum()
    )

    assert (

        monthly["observation_count"].sum()

        == len(df)

    ), "Aggregation row reconciliation failed."

    print("Aggregation reconciliation: PASSED")

    return monthly, group_columns


# =====================================================
# 5. SOURCE ROW TRACEABILITY
# =====================================================

def create_source_trace(df, monthly, group_columns):

    trace = merge_audit.merge(

        df,

        monthly[

            group_columns + ["monthly_id"]

        ],

        on=group_columns,

        how="left",

        validate="many_to_one",

        name="Clean observations + monthly source identifiers"

    )

    if trace["monthly_id"].isna().any():

        raise ValueError(
            "Some source records could not be traced."
        )

    trace = trace[[

        "monthly_id",

        "source_file",

        "source_row",

        "series_name",

        "original_date",

        "original_price",

        "original_unit",

        "standard_price"

    ]]

    trace.to_csv(

        REPORTS_DIR / "monthly_source_trace.csv",

        index=False

    )

    assert len(trace) == len(df)

    print("\nMonthly source trace saved.")

    print("Traceable source rows:", len(trace))


# =====================================================
# 6. YEAR-OVER-YEAR PRICE CHANGE
# =====================================================

def calculate_yoy(monthly):

    print("\n" + "=" * 60)
    print("YEAR-OVER-YEAR PRICE CHANGE")
    print("=" * 60)

    monthly = monthly.copy()

    identity_columns = [

        "iso3_country_code",

        "market_normalized",

        "commodity",

        "price_type",

        "currency",

        "standard_unit"

    ]

    # Reference data from the previous year

    previous = monthly[

        identity_columns

        + ["year", "month_number",

           "median_price", "monthly_id"]

    ].copy()

    # Shift previous-year records forward by one year

    previous["year"] = previous["year"] + 1

    previous = previous.rename(

        columns={

            "median_price": "previous_year_price",

            "monthly_id": "previous_year_monthly_id"

        }

    )

    merge_keys = identity_columns + [

        "year",

        "month_number"

    ]

    before = len(monthly)

    monthly = merge_audit.merge(

        monthly,

        previous,

        on=merge_keys,

        how="left",

        validate="one_to_one",

        name="Monthly prices + same calendar month previous year"

    )

    assert len(monthly) == before

    # Calculate only when both prices are available

    valid = (

        monthly["median_price"].notna()

        & monthly["previous_year_price"].notna()

        & monthly["previous_year_price"].gt(0)

    )

    monthly["yoy_change_pct"] = float("nan")

    monthly.loc[valid, "yoy_change_pct"] = (

        (

            monthly.loc[valid, "median_price"]

            - monthly.loc[valid, "previous_year_price"]

        )

        / monthly.loc[valid, "previous_year_price"]

        * 100

    )

    monthly["yoy_change_pct"] = (

        monthly["yoy_change_pct"].round(2)

    )

    print("Rows before YoY merge:", before)

    print("Rows after YoY merge:", len(monthly))

    print(

        "Available YoY calculations:",

        monthly["yoy_change_pct"].notna().sum()

    )

    print(

        "Unavailable YoY calculations:",

        monthly["yoy_change_pct"].isna().sum()

    )

    return monthly


# =====================================================
# 7. CREATE MONTH X COMMODITY PIVOT
# =====================================================

def create_pivot_table(monthly):

    print("\n" + "=" * 60)
    print("CREATING MONTHLY PIVOT TABLE")
    print("=" * 60)

    pivot = monthly.pivot_table(

        index=[

            "iso3_country_code",

            "market_normalized",

            "price_type",

            "month"

        ],

        columns="commodity",

        values="median_price",

        aggfunc="median",

        dropna=True

    )

    # Preserve months even if all prices are missing.

    full_months = pd.period_range(

        start=config["date_range"]["start"],

        end=config["date_range"]["end"],

        freq="M"

    ).astype(str)

    identities = monthly[[

        "iso3_country_code",

        "market_normalized",

        "price_type"

    ]].drop_duplicates()

    full_index = pd.MultiIndex.from_tuples(

        [

            (*identity, month)

            for identity in identities.itertuples(

                index=False, name=None

            )

            for month in full_months

        ],

        names=pivot.index.names

    )

    pivot = pivot.reindex(full_index)

    pivot = pivot.reindex(

        columns=sorted(monthly["commodity"].unique())

    )

    pivot.columns.name = None

    pivot = pivot.reset_index()

    pivot.to_csv(

        INTERIM_DIR / "monthly_commodity_pivot.csv",

        index=False

    )

    print("Pivot shape:", pivot.shape)

    print("\nPivot sample:")

    print(pivot.head().to_string(index=False))

    return pivot


# =====================================================
# 8. TRANSFORM WORLD BANK DATA
# =====================================================

def transform_world_bank():

    print("\n" + "=" * 60)
    print("WORLD BANK TRANSFORMATION")
    print("=" * 60)

    wb = pd.read_csv(

        INTERIM_DIR / "world_bank_cleaned.csv"

    )

    indicator_names = {

        "FP.CPI.TOTL.ZG": "inflation_pct",

        "PA.NUS.FCRF": "exchange_rate_egp_per_usd"

    }

    wb["indicator_name"] = (

        wb["indicator_code"].map(indicator_names)

    )

    if wb["indicator_name"].isna().any():

        raise ValueError("Unknown indicator code.")

    # Convert indicators from rows into columns

    wide = wb.pivot(

        index=["country_code", "year"],

        columns="indicator_name",

        values="value"

    ).reset_index()

    wide.columns.name = None

    wide = wide.rename(

        columns={"country_code": "iso3_country_code"}

    )

    wide = wide.sort_values("year")

    wide.to_csv(

        INTERIM_DIR / "world_bank_yearly.csv",

        index=False

    )

    print("Original indicator rows:", len(wb))

    print("Transformed yearly rows:", len(wide))

    print("\nYearly indicators:")

    print(wide.to_string(index=False))

    return wide


# =====================================================
# 9. CREATE LATEST MONTH YOY TABLE
# =====================================================

def create_latest_month_summary(monthly):

    latest_month = monthly["month"].max()

    latest = monthly[

        monthly["month"] == latest_month

    ].copy()

    latest = latest.sort_values(

        "yoy_change_pct",

        ascending=False,

        na_position="last"

    )

    columns = [

        "month",

        "commodity",

        "market_normalized",

        "price_type",

        "standard_unit",

        "median_price",

        "previous_year_price",

        "yoy_change_pct"

    ]

    latest = latest[columns]

    latest.to_csv(

        REPORTS_DIR / "latest_month_yoy.csv",

        index=False

    )

    print("\nLatest month:", latest_month)

    print("\nLatest month YoY summary:")

    print(latest.to_string(index=False))

    return latest_month


# =====================================================
# 10. GENERATE TRANSFORMATION REPORT
# =====================================================

def generate_report(df, monthly, pivot, wb, latest_month):

    report_path = (

        REPORTS_DIR / "transformation_report.md"

    )

    with open(

        report_path,

        "w",

        encoding="utf-8"

    ) as file:

        file.write("# Data Transformation Report\n\n")

        file.write(

            "## Date Transformation\n\n"

            f"- First month: {df['month'].min()}\n"

            f"- Last month: {df['month'].max()}\n"

            f"- Unique observed months: "

            f"{df['month'].nunique()}\n\n"

        )

        file.write("## Monthly Aggregation\n\n")

        file.write(

            f"- Input records: {len(df)}\n"

            f"- Aggregated records: {len(monthly)}\n"

            "- Monthly prices calculated using median.\n"

            "- Retail and wholesale remain separate.\n"

            "- Commodity units remain separate.\n"

            "- Missing prices are preserved.\n"

            "- Original source records remain traceable.\n\n"

        )

        file.write("## Year-over-Year Change\n\n")

        file.write(

            "- Compare the same calendar month "

            "in consecutive years.\n"

            "- Missing historical prices are not "

            "replaced with invented values.\n"

            f"- Available YoY calculations: "

            f"{monthly['yoy_change_pct'].notna().sum()}\n"

            f"- Unavailable YoY calculations: "

            f"{monthly['yoy_change_pct'].isna().sum()}\n"

            f"- Latest month: {latest_month}\n\n"

        )

        file.write("## Reshaping\n\n")

        file.write(

            f"- Pivot rows: {len(pivot)}\n"

            f"- Pivot columns: {len(pivot.columns)}\n"

            f"- World Bank yearly rows: {len(wb)}\n\n"

        )

        file.write("## Merge Audit\n\n"
                   "[Transformation merge audit](transformation_merge_audit.csv) records source-to-monthly "
                   "trace matching and calendar-aligned YoY matching, including key cardinality, "
                   "all match categories and rows before/after.\n")

    print("\nTransformation report saved.")

    print("Report:", report_path)


# =====================================================
# 11. MAIN FUNCTION
# =====================================================

def main():

    merge_audit.reset()

    print("=" * 60)

    print("EGYPTIAN FOOD PRICE MONITOR")

    print("STAGE 6: DATA TRANSFORMATION")

    print("=" * 60)

    df = load_data()

    df = transform_dates(df)

    monthly, group_columns = (

        aggregate_monthly_prices(df)

    )

    create_source_trace(

        df,

        monthly,

        group_columns

    )

    monthly = calculate_yoy(monthly)

    pivot = create_pivot_table(monthly)

    wb = transform_world_bank()

    latest_month = create_latest_month_summary(

        monthly

    )

    monthly.to_csv(

        INTERIM_DIR / "monthly_prices_transformed.csv",

        index=False

    )

    generate_report(

        df,

        monthly,

        pivot,

        wb,

        latest_month

    )

    print("\n" + "=" * 60)

    print("DATA TRANSFORMATION COMPLETED SUCCESSFULLY!")

    print("=" * 60)


if __name__ == "__main__":

    main()
