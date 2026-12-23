
# =====================================================
# PROJECT: Egyptian Food Price Monitor
# STAGE 4: DATA CLEANING
# =====================================================

from pathlib import Path
import re

import pandas as pd
import yaml


# =====================================================
# 1. LOAD CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parents[2]

with open(BASE_DIR / "config.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

INTERIM_DIR = BASE_DIR / config["paths"]["interim"]

REJECTED_DIR = BASE_DIR / config["paths"]["rejected"]

REPORTS_DIR = BASE_DIR / config["paths"]["reports"]

for folder in [INTERIM_DIR, REJECTED_DIR, REPORTS_DIR]:
    folder.mkdir(parents=True, exist_ok=True)


# =====================================================
# 2. CLEANING CHANGELOG
# =====================================================

changelog = []

row_changes = []


def log_change(
    source,
    step,
    column,
    rule,
    rows_affected,
    before="",
    after=""
):

    changelog.append({

        "source": source,

        "step": step,

        "column": column,

        "rule": rule,

        "rows_affected": int(rows_affected),

        "before_example": before,

        "after_example": after

    })


def trace_rows(df, mask, source, step):

    for _, row in df.loc[mask].iterrows():

        row_changes.append({

            "source": source,

            "source_file": row.get("source_file", ""),

            "source_row": row.get(
                "source_row",
                row.get("source_record_index", "")
            ),

            "step": step

        })


# =====================================================
# 3. REJECTED ROWS
# =====================================================

def reject_rows(df, mask, reason, rejected):

    removed = df.loc[mask].copy()

    removed["reject_reason"] = reason

    rejected.append(removed)

    return df.loc[~mask].copy()


def save_rejected(rejected, filename, columns):

    if rejected:

        result = pd.concat(
            rejected,
            ignore_index=True
        )

    else:

        result = pd.DataFrame(
            columns=list(columns) + ["reject_reason"]
        )

    result.to_csv(
        REJECTED_DIR / filename,
        index=False
    )

    return len(result)


# =====================================================
# 4. CLEAN FAO DATA
# =====================================================

def clean_fao():

    print("\n" + "=" * 60)
    print("CLEANING FAO DATA")
    print("=" * 60)

    df = pd.read_csv(
        INTERIM_DIR / "fao_profiled.csv"
    )

    original_count = len(df)

    rejected = []

    print("Original rows:", original_count)


    # -------------------------------------------------
    # 4.1 Handle missing country codes
    # -------------------------------------------------

    egypt_mask = df["series_name"].str.startswith(
        "Egypt,",
        na=False
    )

    missing_country = df[
        "iso3_country_code"
    ].isna() & egypt_mask

    df["iso3_country_code"] = df[
        "iso3_country_code"
    ].astype("string")

    trace_rows(
        df,
        missing_country,
        "FAO",
        "Fill country code"
    )

    df.loc[
        missing_country,
        "iso3_country_code"
    ] = config["project"]["country_code"]

    log_change(
        "FAO",
        "Fill missing values",
        "iso3_country_code",
        "Fill confirmed Egyptian records with EGY",
        missing_country.sum(),
        "NaN",
        "EGY"
    )

    print(
        "Country codes filled:",
        missing_country.sum()
    )


    # -------------------------------------------------
    # 4.2 Convert dates
    # -------------------------------------------------

    df["original_date"] = df["Date"]

    df["Date"] = pd.to_datetime(

        df["Date"],

        format="%m/%d/%Y",

        errors="coerce",

        utc=True

    )

    invalid_dates = df["Date"].isna()

    log_change(
        "FAO",
        "Date conversion",
        "Date",
        "Parse MM/DD/YYYY and use UTC",
        df["Date"].notna().sum(),
        "01/01/2017",
        "2017-01-01 UTC"
    )

    trace_rows(
        df,
        df["Date"].notna(),
        "FAO",
        "Convert date to UTC"
    )

    df = reject_rows(
        df,
        invalid_dates,
        "Invalid date",
        rejected
    )

    print(
        "Invalid dates rejected:",
        invalid_dates.sum()
    )


    # -------------------------------------------------
    # 4.3 Validate configured date range
    # -------------------------------------------------

    start = pd.to_datetime(
        config["date_range"]["start"],
        utc=True
    )

    end = pd.to_datetime(
        config["date_range"]["end"],
        utc=True
    )

    outside_range = (
        (df["Date"] < start)
        | (df["Date"] > end)
    )

    log_change(
        "FAO",
        "Date range validation",
        "Date",
        "Reject records outside configured window",
        outside_range.sum()
    )

    df = reject_rows(
        df,
        outside_range,
        "Outside configured date range",
        rejected
    )


    # -------------------------------------------------
    # 4.4 Convert prices to numeric
    # -------------------------------------------------

    original_prices = df["price"].copy()

    df["price"] = pd.to_numeric(
        df["price"],
        errors="coerce"
    )

    invalid_numeric = (
        original_prices.notna()
        & df["price"].isna()
    )

    log_change(
        "FAO",
        "Numeric validation",
        "price",
        "Reject non-numeric prices",
        invalid_numeric.sum()
    )

    df = reject_rows(
        df,
        invalid_numeric,
        "Invalid numeric price",
        rejected
    )


    # -------------------------------------------------
    # 4.5 Handle non-positive prices
    # -------------------------------------------------

    invalid_prices = df["price"] <= 0

    log_change(
        "FAO",
        "Price validation",
        "price",
        "Reject prices less than or equal to zero",
        invalid_prices.sum()
    )

    df = reject_rows(
        df,
        invalid_prices,
        "Non-positive price",
        rejected
    )

    print(
        "Non-positive prices rejected:",
        invalid_prices.sum()
    )


    # -------------------------------------------------
    # 4.6 Missing price policy
    # -------------------------------------------------

    df["is_missing_price"] = df["price"].isna()

    trace_rows(
        df,
        df["is_missing_price"],
        "FAO",
        "Flag missing price"
    )

    log_change(
        "FAO",
        "Missing price policy",
        "price",
        "Preserve missing prices without imputation",
        df["is_missing_price"].sum(),
        "NaN",
        "NaN; flagged"
    )

    print(
        "Missing prices preserved:",
        df["is_missing_price"].sum()
    )


    # -------------------------------------------------
    # 4.7 Remove duplicate records
    # -------------------------------------------------

    business_columns = [

        "Date",

        "iso3_country_code",

        "series_name",

        "price"

    ]

    duplicates = df.duplicated(
        subset=business_columns,
        keep="first"
    )

    log_change(
        "FAO",
        "Deduplication",
        "Date, series_name, price",
        "Remove identical business records",
        duplicates.sum()
    )

    df = reject_rows(
        df,
        duplicates,
        "Duplicate record",
        rejected
    )

    print(
        "Duplicate rows removed:",
        duplicates.sum()
    )

    # Conflicting duplicate keys require manual review.

    key_conflicts = df.duplicated(
        subset=["Date", "series_name"],
        keep=False
    )

    if key_conflicts.any():

        df.loc[key_conflicts].to_csv(
            REPORTS_DIR / "fao_duplicate_review.csv",
            index=False
        )

        raise ValueError(
            "Conflicting FAO duplicate keys require review."
        )


    # -------------------------------------------------
    # 4.8 Detect potential outliers
    # -------------------------------------------------

    df["is_outlier"] = False

    multiplier = config["cleaning"][
        "outlier_iqr_multiplier"
    ]

    for series, group in df.groupby("series_name"):

        prices = group["price"].dropna()

        if prices.empty:
            continue

        q1 = prices.quantile(0.25)

        q3 = prices.quantile(0.75)

        iqr = q3 - q1

        lower = q1 - multiplier * iqr

        upper = q3 + multiplier * iqr

        outlier_mask = (

            (df["series_name"] == series)

            & (

                (df["price"] < lower)

                | (df["price"] > upper)

            )

        )

        df.loc[
            outlier_mask,
            "is_outlier"
        ] = True

    trace_rows(
        df,
        df["is_outlier"],
        "FAO",
        "Flag IQR outlier"
    )

    log_change(
        "FAO",
        "Outlier detection",
        "price",
        "Flag potential outliers using 1.5 x IQR",
        df["is_outlier"].sum(),
        "Unflagged",
        "is_outlier = True"
    )

    print(
        "Potential outliers flagged:",
        df["is_outlier"].sum()
    )


    # -------------------------------------------------
    # 4.9 Save cleaned FAO data
    # -------------------------------------------------

    df = df.sort_values(
        ["series_name", "Date"]
    )

    df.to_csv(
        INTERIM_DIR / "fao_cleaned.csv",
        index=False
    )

    rejected_count = save_rejected(
        rejected,
        "fao_rejected.csv",
        df.columns
    )

    assert original_count == len(df) + rejected_count

    print("FAO cleaned rows:", len(df))

    print("FAO rejected rows:", rejected_count)

    print("FAO row reconciliation: PASSED")

    return original_count, len(df), rejected_count


# =====================================================
# 5. CLEAN WORLD BANK DATA
# =====================================================

def clean_world_bank():

    print("\n" + "=" * 60)
    print("CLEANING WORLD BANK DATA")
    print("=" * 60)

    df = pd.read_csv(
        INTERIM_DIR / "world_bank_profiled.csv"
    )

    original_count = len(df)

    rejected = []

    df["year"] = pd.to_numeric(
        df["year"],
        errors="coerce"
    ).astype("Int64")

    invalid_year = df["year"].isna()

    log_change(
        "World Bank",
        "Data type conversion",
        "year",
        "Convert year to integer",
        df["year"].notna().sum()
    )

    trace_rows(
        df,
        df["year"].notna(),
        "World Bank",
        "Standardize year"
    )

    df = reject_rows(
        df,
        invalid_year,
        "Invalid year",
        rejected
    )

    original_values = df["value"].copy()

    df["value"] = pd.to_numeric(
        df["value"],
        errors="coerce"
    )

    invalid_value = (
        original_values.notna()
        & df["value"].isna()
    )

    log_change(
        "World Bank",
        "Numeric validation",
        "value",
        "Reject non-numeric indicator values",
        invalid_value.sum()
    )

    df = reject_rows(
        df,
        invalid_value,
        "Invalid indicator value",
        rejected
    )

    df["is_missing_value"] = df["value"].isna()

    log_change(
        "World Bank",
        "Missing value policy",
        "value",
        "Do not fabricate missing yearly indicators",
        df["is_missing_value"].sum()
    )

    invalid_country = (
        df["country_code"]
        != config["project"]["country_code"]
    )

    log_change(
        "World Bank",
        "Country validation",
        "country_code",
        "Keep Egypt records only",
        invalid_country.sum()
    )

    df = reject_rows(
        df,
        invalid_country,
        "Unexpected country",
        rejected
    )

    invalid_exchange = (
        (df["indicator_code"] == "PA.NUS.FCRF")
        & (df["value"] <= 0)
    )

    log_change(
        "World Bank",
        "Exchange rate validation",
        "value",
        "Exchange rate must be positive",
        invalid_exchange.sum()
    )

    df = reject_rows(
        df,
        invalid_exchange,
        "Non-positive exchange rate",
        rejected
    )

    duplicates = df.duplicated(

        subset=[
            "country_code",
            "indicator_code",
            "year",
            "value"
        ],

        keep="first"

    )

    log_change(
        "World Bank",
        "Deduplication",
        "country_code, indicator_code, year, value",
        "Remove identical indicator records",
        duplicates.sum()
    )

    df = reject_rows(
        df,
        duplicates,
        "Duplicate World Bank record",
        rejected
    )

    if df.duplicated(
        subset=["country_code", "indicator_code", "year"]
    ).any():

        raise ValueError(
            "Conflicting World Bank records require review."
        )

    df = df.sort_values(
        ["indicator_code", "year"]
    )

    df.to_csv(
        INTERIM_DIR / "world_bank_cleaned.csv",
        index=False
    )

    rejected_count = save_rejected(
        rejected,
        "world_bank_rejected.csv",
        df.columns
    )

    assert original_count == len(df) + rejected_count

    print("World Bank cleaned rows:", len(df))

    print("World Bank rejected rows:", rejected_count)

    print(
        "Available years:",
        sorted(df["year"].unique().tolist())
    )

    print("World Bank row reconciliation: PASSED")

    return original_count, len(df), rejected_count


# =====================================================
# 6. CLEAN WIKIPEDIA DATA
# =====================================================

def clean_text(value):

    if pd.isna(value):
        return pd.NA

    value = str(value)

    value = re.sub(
        r"\[[^\]]*\]",
        "",
        value
    )

    value = re.sub(
        r"\s+",
        " ",
        value
    )

    return value.strip()


def clean_wikipedia():

    print("\n" + "=" * 60)
    print("CLEANING WIKIPEDIA DATA")
    print("=" * 60)

    df = pd.read_csv(
        INTERIM_DIR / "wikipedia_profiled.csv"
    )

    original_count = len(df)

    rejected = []

    column_map = {}

    for column in df.columns:

        name = column.lower().replace(
            "\xa0",
            " "
        )

        if "name name" in name:

            column_map[column] = "governorate"

        elif "area km2" in name:

            column_map[column] = "area_km2"

        elif "area sq mi" in name:

            column_map[column] = "area_sq_mi"

        elif "population" in name:

            column_map[column] = "population"

        elif "density" in name and "per km2" in name:

            column_map[column] = "density_km2"

        elif "density" in name and "per sq mi" in name:

            column_map[column] = "density_sq_mi"

        elif "capital" in name:

            column_map[column] = "capital"

        elif "economic region" in name:

            column_map[column] = "economic_region"

    df = df.rename(columns=column_map)

    log_change(
        "Wikipedia",
        "Rename columns",
        "Headers",
        "Standardize scraped column names",
        len(df),
        "Governorates[25][26] Name Name",
        "governorate"
    )

    required_columns = [
        "governorate",
        "population",
        "area_km2",
        "capital",
        "economic_region"
    ]

    for column in required_columns:

        if column not in df.columns:

            raise ValueError(
                f"Missing expected column: {column}"
            )

    for column in [
        "governorate",
        "capital",
        "economic_region"
    ]:

        before = df[column].astype("string")

        df[column] = df[column].apply(
            clean_text
        ).astype("string")

        changed = (
            before.fillna("")
            != df[column].fillna("")
        )

        trace_rows(
            df,
            changed,
            "Wikipedia",
            f"Clean {column}"
        )

        log_change(
            "Wikipedia",
            "Text cleaning",
            column,
            "Remove footnotes and extra whitespace",
            changed.sum()
        )


    # -------------------------------------------------
    # 6.1 Remove national total row
    # -------------------------------------------------

    total_mask = df["governorate"].str.lower().str.match(

        r"^(total\b|egypt$|grand total\b|all egypt$)",

        na=False

    )

    print(
        "Total rows identified:",
        df.loc[total_mask, "governorate"].tolist()
    )

    log_change(
        "Wikipedia",
        "Remove aggregate row",
        "governorate",
        "Keep individual governorates only",
        total_mask.sum()
    )

    df = reject_rows(
        df,
        total_mask,
        "National aggregate row",
        rejected
    )


    # -------------------------------------------------
    # 6.2 Clean numeric columns
    # -------------------------------------------------

    numeric_columns = [

        "population",

        "area_km2",

        "area_sq_mi",

        "density_km2",

        "density_sq_mi"

    ]

    for column in numeric_columns:

        if column in df.columns:

            cleaned = (

                df[column].astype("string")

                .str.replace(",", "", regex=False)

                .str.replace(
                    r"\[[^\]]*\]",
                    "",
                    regex=True
                )

                .str.strip()

            )

            df[column] = pd.to_numeric(
                cleaned,
                errors="coerce"
            )

            log_change(
                "Wikipedia",
                "Numeric conversion",
                column,
                "Remove commas and parse numeric values",
                df[column].notna().sum()
            )


    # -------------------------------------------------
    # 6.3 Remove identical duplicates
    # -------------------------------------------------

    business_columns = [

        col for col in df.columns

        if col not in [
            "source_file",
            "source_table",
            "source_row"
        ]

    ]

    duplicates = df.duplicated(
        subset=business_columns,
        keep="first"
    )

    log_change(
        "Wikipedia",
        "Deduplication",
        "governorate",
        "Remove identical governorate records",
        duplicates.sum()
    )

    df = reject_rows(
        df,
        duplicates,
        "Duplicate governorate record",
        rejected
    )

    if len(df) != 27 or df["governorate"].nunique() != 27:

        print(df["governorate"].to_string(index=False))

        raise ValueError(
            "Expected 27 unique governorates. "
            "Review the extra or missing rows."
        )

    df = df.sort_values("governorate")

    df.to_csv(
        INTERIM_DIR / "wikipedia_cleaned.csv",
        index=False
    )

    rejected_count = save_rejected(
        rejected,
        "wikipedia_rejected.csv",
        df.columns
    )

    assert original_count == len(df) + rejected_count

    print("Wikipedia cleaned rows:", len(df))

    print("Wikipedia rejected rows:", rejected_count)

    print("Wikipedia row reconciliation: PASSED")

    return original_count, len(df), rejected_count


# =====================================================
# 7. SAVE CLEANING REPORTS
# =====================================================

def save_reports(results):

    pd.DataFrame(changelog).to_csv(

        REPORTS_DIR / "cleaning_changelog.csv",

        index=False

    )

    pd.DataFrame(
        row_changes,
        columns=[
            "source",
            "source_file",
            "source_row",
            "step"
        ]
    ).to_csv(

        REPORTS_DIR / "cleaning_row_trace.csv",

        index=False

    )

    report_path = (
        REPORTS_DIR / "cleaning_summary.md"
    )

    with open(
        report_path,
        "w",
        encoding="utf-8"
    ) as file:

        file.write("# Data Cleaning Summary\n\n")

        file.write(
            "## Missing Value Policy\n\n"
        )

        file.write(
            "- Missing food prices are preserved as NaN.\n"
            "- Missing yearly indicators are not fabricated.\n"
            "- Confirmed Egyptian country codes are filled with EGY.\n"
            "- Missing reference attributes are not invented.\n"
            "- Potential outliers are flagged, not deleted.\n"
            "- Invalid and duplicate rows are saved with reasons.\n\n"
        )

        file.write("## Row Reconciliation\n\n")

        file.write(
            "| Source | Original | Cleaned | Rejected |\n"
        )

        file.write(
            "|---|---:|---:|---:|\n"
        )

        for source, counts in results.items():

            original, cleaned, rejected = counts

            file.write(

                f"| {source} | {original} | "

                f"{cleaned} | {rejected} |\n"

            )

    print("\nCleaning changelog saved.")

    print("Row-level cleaning trace saved.")

    print("Cleaning summary saved.")


# =====================================================
# 8. MAIN FUNCTION
# =====================================================

def main():

    changelog.clear()

    row_changes.clear()

    print("=" * 60)

    print("EGYPTIAN FOOD PRICE MONITOR")

    print("STAGE 4: DATA CLEANING")

    print("=" * 60)

    results = {

        "FAO": clean_fao(),

        "World Bank": clean_world_bank(),

        "Wikipedia": clean_wikipedia()

    }

    save_reports(results)

    print("\n" + "=" * 60)

    print("DATA CLEANING COMPLETED SUCCESSFULLY!")

    print("=" * 60)


if __name__ == "__main__":

    main()
