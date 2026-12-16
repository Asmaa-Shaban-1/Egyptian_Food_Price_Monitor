
# =====================================================
# PROJECT: Egyptian Food Price Monitor
# STAGE 3: DATA PROFILING
# =====================================================

import csv
import json
from pathlib import Path
from io import StringIO

import pandas as pd
import matplotlib.pyplot as plt
import yaml
from bs4 import BeautifulSoup


# =====================================================
# 1. LOAD CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parents[2]

with open(BASE_DIR / "config.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

RAW_DIR = BASE_DIR / config["paths"]["raw"]

FAO_DIR = BASE_DIR / config["sources"]["fao"]["directory"]

WB_DIR = RAW_DIR / "world_bank"

WIKI_DIR = RAW_DIR / "wikipedia"

REPORTS_DIR = BASE_DIR / config["paths"]["reports"]

INTERIM_DIR = BASE_DIR / config["paths"]["interim"]

FIGURES_DIR = BASE_DIR / config["paths"]["figures"]

for folder in [REPORTS_DIR, INTERIM_DIR, FIGURES_DIR]:
    folder.mkdir(parents=True, exist_ok=True)


# =====================================================
# 2. LOAD FAO DATA
# =====================================================

def load_fao_data():

    print("\nLoading FAO data...")

    frames = []

    for file_path in sorted(FAO_DIR.glob("*.csv")):

        with open(
            file_path,
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.reader(file)

            header_index = next(
                (
                    i for i, row in enumerate(reader)
                    if "Date" in row
                    and "iso3_country_code" in row
                ),
                None
            )

        if header_index is None:
            raise ValueError(
                f"Invalid FAO file: {file_path.name}"
            )

        df = pd.read_csv(
            file_path,
            skiprows=header_index,
            encoding="utf-8-sig"
        )

        df["source_row"] = range(
            header_index + 2,
            header_index + len(df) + 2
        )

        df = df.melt(
            id_vars=[
                "Date",
                "iso3_country_code",
                "source_row"
            ],
            var_name="series_name",
            value_name="price"
        )

        df["source_file"] = file_path.name

        frames.append(df)

    if not frames:
        raise FileNotFoundError("No FAO files found.")

    fao_df = pd.concat(
        frames,
        ignore_index=True
    )

    print("FAO shape:", fao_df.shape)

    return fao_df


# =====================================================
# 3. LOAD WORLD BANK DATA
# =====================================================

def load_world_bank_data():

    print("\nLoading World Bank data...")

    records = []

    start_year = config["date_range"]["start"][:4]
    end_year = config["date_range"]["end"][:4]

    date_window = f"{start_year}_{end_year}"

    for indicator in config["sources"]["world_bank"]["indicators"]:

        files = sorted(
            WB_DIR.glob(
                f"{indicator}_{date_window}_page_*.json"
            )
        )

        if not files:
            raise FileNotFoundError(indicator)

        for file_path in files:

            with open(
                file_path,
                encoding="utf-8"
            ) as file:

                data = json.load(file)

            for index, record in enumerate(data[1] or []):

                records.append({

                    "country": record["country"]["value"],

                    "country_code":
                        record["countryiso3code"],

                    "indicator":
                        record["indicator"]["value"],

                    "indicator_code":
                        record["indicator"]["id"],

                    "year": record["date"],

                    "value": record["value"],

                    "source_file": file_path.name,

                    "source_record_index": index
                })

    wb_df = pd.DataFrame(records)

    print("World Bank shape:", wb_df.shape)

    return wb_df


# =====================================================
# 4. LOAD WIKIPEDIA DATA
# =====================================================

def load_wikipedia_data():

    print("\nLoading Wikipedia data...")

    files = sorted(WIKI_DIR.glob("*.html"))

    if not files:
        raise FileNotFoundError(
            "Wikipedia HTML file not found."
        )

    file_path = files[-1]

    soup = BeautifulSoup(
        file_path.read_bytes(),
        "lxml"
    )

    tables = soup.find_all("table")

    print("Total HTML tables:", len(tables))

    candidates = []

    for index, table in enumerate(tables):

        try:

            df = pd.read_html(
                StringIO(str(table))
            )[0]

            if isinstance(df.columns, pd.MultiIndex):

                df.columns = [
                    " ".join(map(str, col))
                    for col in df.columns
                ]

            columns = " ".join(
                map(str, df.columns)
            ).lower()

            if (
                "governorate" in columns
                and "population" in columns
                and len(df) >= 27
            ):

                candidates.append((index, df))

        except ValueError:
            continue

    if not candidates:

        raise ValueError(
            "Governorates table not identified. "
            "Inspect the cached HTML tables."
        )

    table_index, wiki_df = min(
        candidates,
        key=lambda item: abs(len(item[1]) - 27)
    )

    wiki_df.columns = wiki_df.columns.map(str)

    wiki_df["source_file"] = file_path.name

    wiki_df["source_table"] = table_index

    wiki_df["source_row"] = range(
        1, len(wiki_df) + 1
    )

    print("Selected table:", table_index)

    print("Wikipedia shape:", wiki_df.shape)

    print("Columns:", wiki_df.columns.tolist())

    return wiki_df


# =====================================================
# 5. PROFILE DATASETS
# =====================================================

def profile_dataset(df, name, key_columns):

    print("\n" + "=" * 60)
    print(name.upper(), "DATA PROFILE")
    print("=" * 60)

    print("Rows:", len(df))
    print("Columns:", len(df.columns))

    missing = df.isna().sum()

    missing_percentage = (
        df.isna().mean() * 100
    ).round(2)

    provenance_columns = [
        "source_file",
        "source_row",
        "source_table",
        "source_record_index"
    ]

    business_df = df.drop(
        columns=provenance_columns,
        errors="ignore"
    )

    duplicates = business_df.duplicated().sum()

    key_duplicates = df.duplicated(
        subset=key_columns
    ).sum()

    profile = pd.DataFrame({

        "Data Type": df.dtypes.astype(str),

        "Missing Values": missing,

        "Missing Percentage":
            missing_percentage,

        "Unique Values": df.nunique()
    })

    print("\nColumn Profile:")

    print(profile.to_string())

    print("\nDuplicate rows:", duplicates)

    print("Duplicate keys:", key_duplicates)

    return profile, duplicates, key_duplicates


# =====================================================
# 6. FAO NUMERIC STATISTICS
# =====================================================

def analyze_prices(df):

    temp = df.copy()

    temp["numeric_price"] = pd.to_numeric(
        temp["price"],
        errors="coerce"
    )

    stats = temp.groupby(
        "series_name"
    )["numeric_price"].agg(

        count="count",

        minimum="min",

        maximum="max",

        mean="mean",

        median="median",

        std="std"
    ).round(2)

    print("\nFAO Price Statistics:")

    print(stats.to_string())

    invalid_numeric = (
        temp["price"].notna()
        & temp["numeric_price"].isna()
    ).sum()

    non_positive = (
        temp["numeric_price"] <= 0
    ).sum()

    invalid_dates = pd.to_datetime(

        temp["Date"],

        format="%m/%d/%Y",

        errors="coerce"

    ).isna().sum()

    print("\nInvalid numeric prices:", invalid_numeric)

    print("Non-positive prices:", non_positive)

    print("Invalid dates:", invalid_dates)

    return stats, invalid_numeric, non_positive, invalid_dates


# =====================================================
# 7. OUTLIER DETECTION USING IQR
# =====================================================

def detect_outliers(df):

    results = []

    multiplier = config["cleaning"][
        "outlier_iqr_multiplier"
    ]

    for series, group in df.groupby("series_name"):

        prices = pd.to_numeric(
            group["price"],
            errors="coerce"
        ).dropna()

        if prices.empty:
            continue

        q1 = prices.quantile(0.25)

        q3 = prices.quantile(0.75)

        iqr = q3 - q1

        lower = q1 - multiplier * iqr

        upper = q3 + multiplier * iqr

        outliers = prices[
            (prices < lower)
            | (prices > upper)
        ]

        results.append({

            "series_name": series,

            "Q1": q1,

            "Q3": q3,

            "IQR": iqr,

            "lower_bound": lower,

            "upper_bound": upper,

            "outlier_count": len(outliers)
        })

    result = pd.DataFrame(results)

    print("\nPotential Outliers:")

    print(result.to_string(index=False))

    return result


# =====================================================
# 8. PROFILING FIGURES
# =====================================================

def create_figures(fao_df, wb_df, wiki_df):

    datasets = {

        "fao": fao_df,

        "world_bank": wb_df,

        "wikipedia": wiki_df
    }

    for name, df in datasets.items():

        missing = (
            df.isna().mean() * 100
        ).sort_values()

        ax = missing.plot(

            kind="barh",

            figsize=(10, 6),

            title=f"{name.upper()} Missing Values"
        )

        ax.set_xlabel("Missing Values (%)")

        ax.set_ylabel("Columns")

        plt.tight_layout()

        plt.savefig(

            FIGURES_DIR / f"profile_{name}_missing.png",

            dpi=200
        )

        plt.close()

    print("\nProfiling figures saved successfully.")


# =====================================================
# 9. GENERATE DATA QUALITY REPORT
# =====================================================

def generate_report(
    datasets,
    profiles,
    stats,
    outliers,
    invalid_numeric,
    non_positive,
    invalid_dates
):

    report_path = REPORTS_DIR / "data_quality_report.md"

    with open(
        report_path,
        "w",
        encoding="utf-8"
    ) as file:

        file.write("# Data Quality Report\n\n")

        file.write(
            "Project: Egyptian Food Price Monitor\n\n"
        )

        file.write(
            "This report profiles the data before cleaning. "
            "No raw files have been modified.\n\n"
        )

        for name, df in datasets.items():

            profile, duplicates, key_duplicates = profiles[name]

            file.write(f"## {name}\n\n")

            file.write(f"- Rows: {len(df)}\n")

            file.write(
                f"- Columns: {len(df.columns)}\n"
            )

            file.write(
                f"- Duplicate rows: {duplicates}\n"
            )

            file.write(
                f"- Duplicate keys: {key_duplicates}\n"
            )

            file.write(
                f"- Total missing values: "
                f"{df.isna().sum().sum()}\n\n"
            )

            file.write("### Column Profile\n\n")

            file.write("```text\n")

            file.write(profile.to_string())

            file.write("\n```\n\n")

        file.write("## Profiling figures\n\n")
        for source in ["fao", "world_bank", "wikipedia"]:
            file.write(f"![{source} missingness](figures/profile_{source}_missing.png)\n\n")

        file.write("## FAO Price Statistics\n\n")

        file.write("```text\n")

        file.write(stats.to_string())

        file.write("\n```\n\n")

        file.write(
            f"- Invalid numeric prices: {invalid_numeric}\n"
        )

        file.write(
            f"- Non-positive prices: {non_positive}\n"
        )

        file.write(
            f"- Invalid dates: {invalid_dates}\n\n"
        )

        file.write("## Potential Outliers (IQR)\n\n")

        file.write("```text\n")

        file.write(outliers.to_string(index=False))

        file.write("\n```\n\n")

        file.write(
            "Potential outliers are flagged for review, "
            "not automatically deleted. High prices may "
            "represent genuine inflation or price shocks.\n"
        )

    print("\nData quality report created successfully.")

    print("Report:", report_path)


# =====================================================
# 10. MAIN FUNCTION
# =====================================================

def main():

    print("=" * 60)

    print("EGYPTIAN FOOD PRICE MONITOR")

    print("STAGE 3: DATA PROFILING")

    print("=" * 60)

    fao_df = load_fao_data()

    wb_df = load_world_bank_data()

    wiki_df = load_wikipedia_data()

    datasets = {

        "FAO": fao_df,

        "World Bank": wb_df,

        "Wikipedia": wiki_df
    }

    profiles = {

        "FAO": profile_dataset(
            fao_df,
            "FAO",
            ["series_name", "Date"]
        ),

        "World Bank": profile_dataset(
            wb_df,
            "World Bank",
            ["country_code", "indicator_code", "year"]
        ),

        "Wikipedia": profile_dataset(
            wiki_df,
            "Wikipedia",
            [
                col for col in wiki_df.columns
                if "governorate" in col.lower()
            ][:1]
        )
    }

    stats, invalid_numeric, non_positive, invalid_dates = (
        analyze_prices(fao_df)
    )

    outliers = detect_outliers(fao_df)

    create_figures(
        fao_df,
        wb_df,
        wiki_df
    )

    generate_report(

        datasets,

        profiles,

        stats,

        outliers,

        invalid_numeric,

        non_positive,

        invalid_dates
    )

    # Save parsed copies before cleaning

    fao_df.to_csv(

        INTERIM_DIR / "fao_profiled.csv",

        index=False
    )

    wb_df.to_csv(

        INTERIM_DIR / "world_bank_profiled.csv",

        index=False
    )

    wiki_df.to_csv(

        INTERIM_DIR / "wikipedia_profiled.csv",

        index=False
    )

    print("\n" + "=" * 60)

    print("DATA PROFILING COMPLETED SUCCESSFULLY!")

    print("=" * 60)


if __name__ == "__main__":

    main()
