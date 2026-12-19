
# =====================================================
# PROJECT: Egyptian Food Price Monitor
# STAGE 7: DATA INTEGRATION
# =====================================================

from pathlib import Path

import pandas as pd
import yaml


# =====================================================
# 1. LOAD CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

with open(BASE_DIR / "config.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

INTERIM_DIR = BASE_DIR / config["paths"]["interim"]

REPORTS_DIR = BASE_DIR / config["paths"]["reports"]

FINAL_DIR = BASE_DIR / config["paths"]["final"]

for folder in [INTERIM_DIR, REPORTS_DIR, FINAL_DIR]:
    folder.mkdir(parents=True, exist_ok=True)


merge_results = []


# =====================================================
# 2. LOAD DATASETS
# =====================================================

def load_datasets():

    print("\nLoading datasets...")

    monthly = pd.read_csv(
        INTERIM_DIR / "monthly_prices_transformed.csv"
    )

    world_bank = pd.read_csv(
        INTERIM_DIR / "world_bank_yearly.csv"
    )

    governorates = pd.read_csv(
        INTERIM_DIR / "wikipedia_text_processed.csv"
    )

    market_mapping = pd.read_csv(
        REPORTS_DIR / "market_match_review.csv"
    )

    print("FAO monthly shape:", monthly.shape)

    print("World Bank shape:", world_bank.shape)

    print("Governorates shape:", governorates.shape)

    print("Market mapping shape:", market_mapping.shape)

    return monthly, world_bank, governorates, market_mapping


# =====================================================
# 3. CHECK MERGE CARDINALITY
# =====================================================

def check_unique_keys(df, keys, source_name):

    if df[keys].isna().any().any():

        raise ValueError(
            f"Missing merge keys in {source_name}"
        )

    duplicates = df.duplicated(
        subset=keys,
        keep=False
    )

    if duplicates.any():

        print(
            df.loc[duplicates, keys]
            .to_string(index=False)
        )

        raise ValueError(
            f"Duplicate merge keys in {source_name}"
        )

    print(
        f"{source_name} unique keys: PASSED"
    )


# =====================================================
# 4. AUDITED LEFT MERGE
# =====================================================

def audited_merge(
    left,
    right,
    keys,
    merge_name,
    indicator_name
):

    print("\n" + "=" * 60)

    print(merge_name.upper())

    print("=" * 60)

    check_unique_keys(
        right,
        keys,
        merge_name + " right dataset"
    )

    left_count = len(left)

    right_count = len(right)

    # Outer merge is used only for auditing

    audit = left[keys].merge(

        right[keys],

        on=keys,

        how="outer",

        indicator=True,

        validate="many_to_one"

    )

    counts = audit["_merge"].value_counts()

    matched = int(counts.get("both", 0))

    left_only = int(counts.get("left_only", 0))

    right_only = int(counts.get("right_only", 0))

    # Left join preserves the original price records

    merged = left.merge(

        right,

        on=keys,

        how="left",

        validate="many_to_one",

        indicator=indicator_name

    )

    after_count = len(merged)

    if after_count != left_count:

        raise ValueError(
            f"Unexpected row count after {merge_name}"
        )

    merge_results.append({

        "merge": merge_name,

        "keys": ", ".join(keys),

        "cardinality": "many_to_one",

        "left_rows": left_count,

        "right_rows": right_count,

        "matched": matched,

        "left_only": left_only,

        "right_only": right_only,

        "rows_after": after_count

    })

    print("Merge keys:", keys)

    print("Cardinality: many_to_one")

    print("Left rows:", left_count)

    print("Right rows:", right_count)

    print("Matched rows:", matched)

    print("Left only:", left_only)

    print("Right only:", right_only)

    print("Rows after merge:", after_count)

    print("Row reconciliation: PASSED")

    return merged


# =====================================================
# 5. MERGE FAO AND WORLD BANK
# =====================================================

def merge_economic_data(monthly, world_bank):

    keys = [

        "iso3_country_code",

        "year"

    ]

    merged = audited_merge(

        monthly,

        world_bank,

        keys,

        "FAO + World Bank",

        "economic_merge_status"

    )

    merged["economic_data_available"] = (

        merged["inflation_pct"].notna()

        & merged["exchange_rate_egp_per_usd"].notna()

    )

    missing_years = sorted(

        merged.loc[

            ~merged["economic_data_available"],

            "year"

        ].unique().tolist()

    )

    print(
        "\nYears with unavailable economic data:",
        missing_years
    )

    print(

        "Rows missing inflation:",

        merged["inflation_pct"].isna().sum()

    )

    print(

        "Rows missing exchange rate:",

        merged["exchange_rate_egp_per_usd"].isna().sum()

    )

    # Save unmatched economic records

    unmatched = merged.loc[

        merged["economic_merge_status"] == "left_only",

        ["monthly_id", "month", "commodity", "year"]

    ]

    unmatched.to_csv(

        REPORTS_DIR / "unmatched_economic_records.csv",

        index=False

    )

    return merged


# =====================================================
# 6. ATTACH MARKET MAPPING
# =====================================================

def merge_market_mapping(df, market_mapping):

    # Stop if a fuzzy match still requires review

    requires_review = (

        market_mapping["review_required"]

        .astype(str)

        .str.lower()

        .eq("true")

    )

    if requires_review.any():

        raise ValueError(
            "Unreviewed market matches found. "
            "Review market_match_review.csv first."
        )

    columns = [

        "market_normalized",

        "matched_governorate",

        "match_method",

        "similarity_score"

    ]

    mapping = market_mapping[columns].copy()

    merged = audited_merge(

        df,

        mapping,

        ["market_normalized"],

        "FAO + Market Mapping",

        "market_merge_status"

    )

    if merged["matched_governorate"].isna().any():

        raise ValueError(
            "Some markets do not have a mapping."
        )

    merged = merged.rename(

        columns={

            "matched_governorate": "governorate"

        }

    )

    return merged


# =====================================================
# 7. ATTACH GOVERNORATE DATA
# =====================================================

def merge_geographic_data(df, governorates):

    print("\n" + "=" * 60)

    print("GEOGRAPHIC INTEGRATION")

    print("=" * 60)

    national_mask = df["governorate"].eq("national")

    print(
        "National records:",
        national_mask.sum()
    )

    print(
        "Local market records:",
        (~national_mask).sum()
    )

    reference = governorates[[

        "governorate",

        "population",

        "area_km2",

        "capital",

        "economic_region",

        "source_file",

        "source_table",

        "source_row"

    ]].copy()

    reference = reference.rename(

        columns={

            "population": "governorate_population",

            "area_km2": "governorate_area_km2",

            "capital": "governorate_capital",

            "source_file": "geo_source_file",

            "source_table": "geo_source_table",

            "source_row": "geo_source_row"

        }

    )

    merged = audited_merge(

        df,

        reference,

        ["governorate"],

        "FAO + Wikipedia Governorates",

        "geographic_merge_status"

    )

    # National averages are not individual governorates

    merged["geographic_merge_status"] = (

        merged["geographic_merge_status"]

        .astype("string")

    )

    national_mask = merged["governorate"].eq("national")

    merged.loc[

        national_mask,

        "geographic_merge_status"

    ] = "national_not_applicable"

    merged["geographic_level"] = "governorate"

    merged.loc[

        national_mask,

        "geographic_level"

    ] = "national"

    unresolved = (

        ~national_mask

        & merged["geographic_merge_status"].ne("both")

    )

    print(
        "\nUnresolved local markets:",
        unresolved.sum()
    )

    if unresolved.any():

        merged.loc[unresolved].to_csv(

            REPORTS_DIR / "unmatched_local_markets.csv",

            index=False

        )

        raise ValueError(
            "Unresolved local markets require review."
        )

    # Preserve the governorate reference dataset

    governorates.to_csv(

        FINAL_DIR / "governorates_reference.csv",

        index=False

    )

    print(
        "Governorate reference rows:",
        len(governorates)
    )

    print(
        "National records correctly classified:",
        national_mask.sum()
    )

    return merged


# =====================================================
# 8. ECONOMIC SOURCE TRACEABILITY
# =====================================================

def create_economic_trace(df):

    print("\nCreating economic source trace...")

    wb = pd.read_csv(

        INTERIM_DIR / "world_bank_cleaned.csv"

    )

    trace = df[[

        "monthly_id",

        "iso3_country_code",

        "year"

    ]].merge(

        wb[[

            "country_code",

            "year",

            "indicator_code",

            "source_file",

            "source_record_index"

        ]].rename(

            columns={

                "country_code": "iso3_country_code"

            }

        ),

        on=["iso3_country_code", "year"],

        how="left",

        validate="many_to_many"

    )

    trace["source_available"] = (

        trace["source_file"].notna()

    )

    trace.to_csv(

        REPORTS_DIR / "economic_source_trace.csv",

        index=False

    )

    print("Economic trace rows:", len(trace))


# =====================================================
# 9. FINALIZE INTEGRATED DATASET
# =====================================================

def finalize_dataset(df):

    print("\n" + "=" * 60)

    print("FINALIZING INTEGRATED DATASET")

    print("=" * 60)

    df = df.copy()

    # Indicators are yearly, not monthly

    df["economic_indicator_frequency"] = "annual"

    df["population_reference_year"] = (

        pd.Series(pd.NA, index=df.index, dtype="Int64")

    )

    has_population = (

        df["governorate_population"].notna()

    )

    df.loc[

        has_population,

        "population_reference_year"

    ] = 2023

    # Monthly row IDs must remain unique

    if df["monthly_id"].duplicated().any():

        raise ValueError(
            "Duplicate monthly IDs after integration."
        )

    df = df.sort_values(

        ["month", "commodity", "price_type"]

    ).reset_index(drop=True)

    output_path = (

        INTERIM_DIR / "integrated_monthly_prices.csv"

    )

    df.to_csv(

        output_path,

        index=False

    )

    print("Integrated rows:", len(df))

    print("Integrated columns:", len(df.columns))

    print("Unique monthly IDs:", df["monthly_id"].nunique())

    print("\nIntegrated dataset sample:")

    sample_columns = [

        "month",

        "commodity",

        "median_price",

        "standard_unit",

        "inflation_pct",

        "exchange_rate_egp_per_usd",

        "governorate"

    ]

    print(

        df[sample_columns]

        .head(10)

        .to_string(index=False)

    )

    print("\nSaved at:", output_path)

    return df


# =====================================================
# 10. GENERATE INTEGRATION REPORT
# =====================================================

def generate_report(df):

    summary = pd.DataFrame(merge_results)

    summary.to_csv(

        REPORTS_DIR / "merge_summary.csv",

        index=False

    )

    report_path = REPORTS_DIR / "integration_report.md"

    with open(

        report_path,

        "w",

        encoding="utf-8"

    ) as file:

        file.write("# Data Integration Report\n\n")

        file.write(

            "Project: Egyptian Food Price Monitor\n\n"

        )

        file.write(

            "All main dataset joins use left joins "

            "to preserve monthly food price records.\n\n"

        )

        for result in merge_results:

            file.write(

                f"## {result['merge']}\n\n"

            )

            file.write(

                f"- Join keys: {result['keys']}\n"

                f"- Cardinality: {result['cardinality']}\n"

                f"- Left rows: {result['left_rows']}\n"

                f"- Right rows: {result['right_rows']}\n"

                f"- Matched rows: {result['matched']}\n"

                f"- Left-only rows: {result['left_only']}\n"

                f"- Right-only rows: {result['right_only']}\n"

                f"- Rows after merge: {result['rows_after']}\n"

                "- Row reconciliation: PASSED\n\n"

            )

        file.write("## Economic Data Availability\n\n")

        file.write(

            "- Inflation and exchange rate are annual indicators.\n"

            "- Annual values are attached to monthly records "

            "using country code and year.\n"

            "- Missing yearly values are not imputed.\n"

        )

        file.write(

            f"- Rows with both economic indicators: "

            f"{df['economic_data_available'].sum()}\n"

        )

        file.write(

            f"- Rows without complete economic indicators: "

            f"{(~df['economic_data_available']).sum()}\n\n"

        )

        file.write("## Geographic Integration\n\n")

        file.write(

            "- National Average is classified as national.\n"

            "- National prices are not assigned to "

            "individual governorates.\n"

            "- Governorate attributes are not applicable "

            "to national price records.\n"

            "- The 27 governorates are retained "

            "as a separate reference dataset.\n\n"

        )

        file.write(

            f"- National records: "

            f"{df['geographic_level'].eq('national').sum()}\n"

        )

        file.write(

            f"- Governorate-level records: "

            f"{df['geographic_level'].eq('governorate').sum()}\n\n"

        )

        file.write("## Final Integration Result\n\n")

        file.write(

            f"- Integrated rows: {len(df)}\n"

            f"- Integrated columns: {len(df.columns)}\n"

            f"- Unique monthly IDs: "

            f"{df['monthly_id'].nunique()}\n"

            "- Source traceability is preserved.\n"

        )

    print("\nIntegration report created successfully.")

    print("Report:", report_path)


# =====================================================
# 11. MAIN FUNCTION
# =====================================================

def main():

    merge_results.clear()

    print("=" * 60)

    print("EGYPTIAN FOOD PRICE MONITOR")

    print("STAGE 7: DATA INTEGRATION")

    print("=" * 60)

    monthly, world_bank, governorates, mapping = (

        load_datasets()

    )

    original_count = len(monthly)

    integrated = merge_economic_data(

        monthly,

        world_bank

    )

    integrated = merge_market_mapping(

        integrated,

        mapping

    )

    integrated = merge_geographic_data(

        integrated,

        governorates

    )

    integrated = finalize_dataset(integrated)

    create_economic_trace(integrated)

    generate_report(integrated)

    assert len(integrated) == original_count

    print("\nFinal row reconciliation: PASSED")

    print("\n" + "=" * 60)

    print("DATA INTEGRATION COMPLETED SUCCESSFULLY!")

    print("=" * 60)


if __name__ == "__main__":

    main()
