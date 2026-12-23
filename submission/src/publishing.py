
# =====================================================
# PROJECT: Egyptian Food Price Monitor
# STAGE 10: DATA PUBLISHING
# =====================================================

import json
import hashlib

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml


# =====================================================
# 1. LOAD CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parents[2]

with open(BASE_DIR / "config.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

INTERIM_DIR = BASE_DIR / config["paths"]["interim"]

FINAL_DIR = BASE_DIR / config["paths"]["final"]

REPORTS_DIR = BASE_DIR / config["paths"]["reports"]

RAW_DIR = BASE_DIR / config["paths"]["raw"]

FINAL_DIR.mkdir(parents=True, exist_ok=True)

REPORTS_DIR.mkdir(parents=True, exist_ok=True)


# =====================================================
# 2. VALIDATION GATE
# =====================================================

def check_validation():

    print("\nChecking validation results...")

    results = pd.read_csv(
        REPORTS_DIR / "validation_results.csv"
    )

    passed = (
        results["passed"]
        .astype(str)
        .str.lower()
        .eq("true")
    )

    total = len(results)

    passed_count = int(passed.sum())

    failed_count = total - passed_count

    print("Total checks:", total)

    print("Passed checks:", passed_count)

    print("Failed checks:", failed_count)

    if total < 8 or failed_count > 0:

        raise ValueError(
            "Publishing blocked: validation requirements "
            "are not satisfied."
        )

    print("Validation gate: PASSED")

    return total


# =====================================================
# 3. LOAD FINAL DATA
# =====================================================

def load_data():

    df = pd.read_csv(
        INTERIM_DIR / "integrated_monthly_prices.csv"
    )

    print("\nDataset rows:", len(df))

    print("Dataset columns:", len(df.columns))

    if df.empty:

        raise ValueError("Integrated dataset is empty.")

    if df["monthly_id"].duplicated().any():

        raise ValueError("Duplicate monthly IDs found.")

    return df


# =====================================================
# 4. PUBLISH FINAL MONTHLY DATASET
# =====================================================

def publish_dataset(df):

    output_path = (
        FINAL_DIR / "egypt_food_prices_monthly.csv"
    )

    df.to_csv(
        output_path,
        index=False,
        encoding="utf-8"
    )

    # Verify the published file

    published = pd.read_csv(output_path)

    assert published.shape == df.shape

    assert published["monthly_id"].is_unique

    pd.testing.assert_frame_equal(
        df.reset_index(drop=True),
        published.reset_index(drop=True),
        check_dtype=False
    )

    print("\nFinal monthly dataset published.")

    print("File:", output_path)

    print("Published rows:", len(published))

    print("Published columns:", len(published.columns))

    return output_path


# =====================================================
# 5. PUBLISH MONTHLY PIVOT TABLE
# =====================================================

def publish_pivot():

    pivot = pd.read_csv(
        INTERIM_DIR / "monthly_commodity_pivot.csv"
    )

    output_path = (
        FINAL_DIR / "egypt_food_prices_pivot.csv"
    )

    pivot.to_csv(
        output_path,
        index=False
    )

    print("\nMonthly pivot table published.")

    print("Pivot rows:", len(pivot))

    print("Pivot columns:", len(pivot.columns))

    return pivot


# =====================================================
# 6. DATA DICTIONARY DEFINITIONS
# =====================================================

COLUMN_DEFINITIONS = {

    "monthly_id":
        "Unique identifier for each monthly price record.",

    "iso3_country_code":
        "ISO alpha-3 country code. EGY represents Egypt.",

    "country":
        "Country name.",

    "month":
        "Observation month in YYYY-MM format.",

    "year":
        "Calendar year of the monthly observation.",

    "month_number":
        "Calendar month number from 1 to 12.",

    "market_normalized":
        "Standardized market name. National represents Egypt-wide prices.",

    "commodity":
        "Original food commodity name.",

    "price_type":
        "Price category: RETAIL or WHOLESALE.",

    "currency":
        "Currency code. EGP represents Egyptian pounds.",

    "standard_unit":
        "Standardized measurement unit: kg, liter or unit.",

    "median_price":
        "Median available standardized food price for the month.",

    "mean_price":
        "Arithmetic mean of available standardized monthly prices.",

    "min_price":
        "Minimum available standardized price within the monthly group.",

    "max_price":
        "Maximum available standardized price within the monthly group.",

    "observation_count":
        "Total original observations contributing to the monthly group.",

    "valid_price_count":
        "Number of non-missing valid price observations.",

    "outlier_count":
        "Number of observations flagged as potential IQR outliers.",

    "missing_price_count":
        "Number of missing price observations in the monthly group.",

    "is_missing_price":
        "True when no valid monthly median price is available.",

    "has_outlier":
        "True when the monthly group contains a potential outlier.",

    "previous_year_price":
        "Median price for the same commodity and calendar month one year earlier.",

    "previous_year_monthly_id":
        "Identifier of the corresponding previous-year monthly record.",

    "yoy_change_pct":
        "Percentage price change compared with the same month in the previous year.",

    "exchange_rate_egp_per_usd":
        "World Bank annual official exchange rate in EGP per USD.",

    "inflation_pct":
        "World Bank annual consumer price inflation percentage.",

    "economic_merge_status":
        "Result of joining monthly prices with annual economic indicators.",

    "economic_data_available":
        "True when both annual inflation and exchange rate are available.",

    "governorate":
        "Matched governorate name or national classification.",

    "match_method":
        "Method used to match the market with its geographic classification.",

    "similarity_score":
        "Text similarity score from 0 to 100, when applicable.",

    "market_merge_status":
        "Result of joining monthly prices with the market mapping table.",

    "governorate_population":
        "Governorate population estimate from the geographic reference.",

    "governorate_area_km2":
        "Governorate area in square kilometers.",

    "governorate_capital":
        "Administrative capital of the governorate.",

    "economic_region":
        "Economic region associated with the governorate.",

    "geo_source_file":
        "Original cached geographic source filename.",

    "geo_source_table":
        "Source HTML table identifier.",

    "geo_source_row":
        "Original geographic reference row identifier.",

    "geographic_merge_status":
        "Geographic join result, including national_not_applicable.",

    "geographic_level":
        "Geographic observation level: national or governorate.",

    "economic_indicator_frequency":
        "Frequency of economic indicators, which is annual.",

    "population_reference_year":
        "Reference year of governorate population estimates."

}


# =====================================================
# 7. COLUMN SOURCE DEFINITIONS
# =====================================================

def identify_source(column):

    world_bank_columns = {

        "exchange_rate_egp_per_usd",
        "inflation_pct",
        "economic_indicator_frequency",
        "economic_merge_status",
        "economic_data_available"

    }

    wikipedia_columns = {

        "governorate_population",
        "governorate_area_km2",
        "governorate_capital",
        "economic_region",
        "geo_source_file",
        "geo_source_table",
        "geo_source_row",
        "population_reference_year"

    }

    geographic_columns = {

        "governorate",
        "match_method",
        "similarity_score",
        "market_merge_status",
        "geographic_merge_status",
        "geographic_level"

    }

    derived_columns = {

        "monthly_id",
        "median_price",
        "mean_price",
        "min_price",
        "max_price",
        "observation_count",
        "valid_price_count",
        "outlier_count",
        "missing_price_count",
        "is_missing_price",
        "has_outlier",
        "previous_year_price",
        "previous_year_monthly_id",
        "yoy_change_pct"

    }

    if column in world_bank_columns:

        return "World Bank / Integration"

    if column in wikipedia_columns:

        return "Wikipedia"

    if column in geographic_columns:

        return "FAO / Wikipedia / Integration"

    if column in derived_columns:

        return "Derived from FAO"

    return "FAO"


# =====================================================
# 8. DEFINE COLUMN UNITS
# =====================================================

def identify_unit(column):

    if column in [

        "median_price",
        "mean_price",
        "min_price",
        "max_price",
        "previous_year_price"

    ]:

        return "EGP per standard_unit"

    if column in [

        "inflation_pct",
        "yoy_change_pct"

    ]:

        return "Percent"

    if column == "exchange_rate_egp_per_usd":

        return "EGP/USD"

    if column == "governorate_area_km2":

        return "km2"

    if column == "governorate_population":

        return "Persons"

    if column == "similarity_score":

        return "Score from 0 to 100"

    if column.endswith("_count"):

        return "Count"

    return "Not applicable"


# =====================================================
# 9. GENERATE DATA DICTIONARY
# =====================================================

def create_data_dictionary(df):

    records = []

    unknown_columns = []

    for column in df.columns:

        if column not in COLUMN_DEFINITIONS:

            unknown_columns.append(column)

        available = df[column].dropna()

        example = (

            str(available.iloc[0])

            if not available.empty

            else ""

        )

        records.append({

            "column": column,

            "data_type": str(df[column].dtype),

            "description": COLUMN_DEFINITIONS.get(
                column,
                "Definition requires review."
            ),

            "source": identify_source(column),

            "unit": identify_unit(column),

            "missing_count":
                int(df[column].isna().sum()),

            "missing_percentage":
                round(df[column].isna().mean() * 100, 2),

            "example": example

        })

    if unknown_columns:

        raise ValueError(
            f"Undefined dictionary columns: {unknown_columns}"
        )

    dictionary = pd.DataFrame(records)

    dictionary.to_csv(
        FINAL_DIR / "data_dictionary.csv",
        index=False
    )

    report_path = (
        REPORTS_DIR / "data_dictionary.md"
    )

    with open(
        report_path,
        "w",
        encoding="utf-8"
    ) as file:

        file.write("# Data Dictionary\n\n")

        file.write(
            "Project: Egyptian Food Price Monitor\n\n"
        )

        file.write(
            "| Column | Type | Description | Source | Unit |\n"
        )

        file.write(
            "|---|---|---|---|---|\n"
        )

        for _, row in dictionary.iterrows():

            file.write(

                f"| {row['column']} "

                f"| {row['data_type']} "

                f"| {row['description']} "

                f"| {row['source']} "

                f"| {row['unit']} |\n"

            )

    print("\nData dictionary created.")

    print("Documented columns:", len(dictionary))

    return dictionary


# =====================================================
# 10. CALCULATE FILE HASH
# =====================================================

def calculate_sha256(path):

    sha256 = hashlib.sha256()

    with open(path, "rb") as file:

        for block in iter(
            lambda: file.read(65536),
            b""
        ):

            sha256.update(block)

    return sha256.hexdigest()


# =====================================================
# 11. CREATE DATASET METADATA
# =====================================================

def create_metadata(df, output_path, validation_count):

    sources = {

        "FAO": config["sources"]["fao"]["url"],

        "World Bank":
            config["sources"]["world_bank"]["base_url"],

        "Wikipedia":
            config["sources"]["wikipedia"]["url"]

    }

    metadata = {

        "project_name":
            config["project"]["name"],

        "country": "Egypt",

        "country_code": "EGY",

        "dataset_file": output_path.name,

        "published_at_utc":
            datetime.now(timezone.utc).isoformat(),

        "rows": int(len(df)),

        "columns": int(len(df.columns)),

        "first_month": str(df["month"].min()),

        "last_month": str(df["month"].max()),

        "unique_months":
            int(df["month"].nunique()),

        "unique_commodities":
            int(df["commodity"].nunique()),

        "price_frequency": "monthly",

        "economic_indicator_frequency": "annual",

        "currency": "EGP",

        "standard_units":
            sorted(df["standard_unit"].unique().tolist()),

        "missing_monthly_prices":
            int(df["median_price"].isna().sum()),

        "available_yoy_values":
            int(df["yoy_change_pct"].notna().sum()),

        "missing_economic_records":
            int(df["inflation_pct"].isna().sum()),

        "national_records":
            int(df["geographic_level"].eq("national").sum()),

        "validation_checks_passed":
            validation_count,

        "sha256":
            calculate_sha256(output_path),

        "raw_manifest":
            str(
                (RAW_DIR / "MANIFEST.csv")
                .relative_to(BASE_DIR)
            ),

        "sources": sources,

        "refresh_frequency":
            config["publishing"]["refresh_frequency"],

        "limitations": [

            "FAO prices are national retail averages.",

            "Local governorate price series are unavailable "
            "in the collected data.",

            "Wholesale prices are not present "
            "in the collected data.",

            "Missing prices are not imputed.",

            "Potential outliers are retained and flagged.",

            "Economic indicators are annual, not monthly.",

            "Some recent years lack economic indicators.",

            "FAO snapshots currently originate from "
            "manual chart-data exports."

        ]

    }

    output = FINAL_DIR / "dataset_metadata.json"

    with open(
        output,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            metadata,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nDataset metadata created.")

    print("Metadata file:", output)

    return metadata


# =====================================================
# 12. CREATE PUBLISHED FILE MANIFEST
# =====================================================

def create_output_manifest():

    filenames = [

        "egypt_food_prices_monthly.csv",

        "egypt_food_prices_pivot.csv",

        "governorates_reference.csv",

        "data_dictionary.csv",

        "dataset_metadata.json"

    ]

    records = []

    for filename in filenames:

        path = FINAL_DIR / filename

        if not path.is_file():

            raise FileNotFoundError(path)

        records.append({

            "file": filename,

            "size_bytes": path.stat().st_size,

            "sha256": calculate_sha256(path)

        })

    manifest = pd.DataFrame(records)

    manifest.to_csv(
        FINAL_DIR / "published_manifest.csv",
        index=False
    )

    print("\nPublished file manifest created.")

    print("Verified published files:", len(manifest))


# =====================================================
# 13. GENERATE PUBLISHING REPORT
# =====================================================

def generate_report(df, pivot, dictionary, metadata):

    path = REPORTS_DIR / "publishing_report.md"

    with open(
        path,
        "w",
        encoding="utf-8"
    ) as file:

        file.write("# Data Publishing Report\n\n")

        file.write(
            "Project: Egyptian Food Price Monitor\n\n"
        )

        file.write("## Final Dataset\n\n")

        file.write(

            f"- Rows: {len(df)}\n"

            f"- Columns: {len(df.columns)}\n"

            f"- First month: {metadata['first_month']}\n"

            f"- Last month: {metadata['last_month']}\n"

            f"- Commodities: {metadata['unique_commodities']}\n"

            f"- Validation checks passed: "

            f"{metadata['validation_checks_passed']}\n\n"

        )

        file.write("## Published Deliverables\n\n")

        file.write(

            "| File | Purpose |\n"

            "|---|---|\n"

            "| egypt_food_prices_monthly.csv | Final monthly dataset |\n"

            "| egypt_food_prices_pivot.csv | Monthly commodity pivot |\n"

            "| governorates_reference.csv | Geographic reference |\n"

            "| data_dictionary.csv | Column definitions |\n"

            "| dataset_metadata.json | Dataset documentation |\n"

            "| published_manifest.csv | Published file hashes |\n\n"

        )

        file.write("## Dataset Limitations\n\n")

        for limitation in metadata["limitations"]:

            file.write(f"- {limitation}\n")

        file.write("\n## Publication Summary\n\n")

        file.write(

            f"- Pivot rows: {len(pivot)}\n"

            f"- Dictionary entries: {len(dictionary)}\n"

            f"- Published UTC: {metadata['published_at_utc']}\n"

            f"- Refresh frequency: {metadata['refresh_frequency']}\n"

            "- Publication status: SUCCESS\n"

        )

    print("\nPublishing report created.")

    print("Report:", path)


# =====================================================
# 14. MAIN FUNCTION
# =====================================================

def main():

    print("=" * 60)

    print("EGYPTIAN FOOD PRICE MONITOR")

    print("STAGE 10: DATA PUBLISHING")

    print("=" * 60)

    validation_count = check_validation()

    df = load_data()

    output_path = publish_dataset(df)

    pivot = publish_pivot()

    dictionary = create_data_dictionary(df)

    metadata = create_metadata(
        df,
        output_path,
        validation_count
    )

    create_output_manifest()

    generate_report(
        df,
        pivot,
        dictionary,
        metadata
    )

    print("\n" + "=" * 60)

    print("Final dataset rows:", len(df))

    print("Final dataset columns:", len(df.columns))

    print("Data dictionary entries:", len(dictionary))

    print("Final directory:", FINAL_DIR)

    print("DATA PUBLISHING COMPLETED SUCCESSFULLY!")

    print("=" * 60)


if __name__ == "__main__":

    main()
