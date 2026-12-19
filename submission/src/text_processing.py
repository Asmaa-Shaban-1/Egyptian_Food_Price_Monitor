
# =====================================================
# PROJECT: Egyptian Food Price Monitor
# STAGE 5: TEXT PROCESSING AND UNIT STANDARDIZATION
# =====================================================

import re
import unicodedata

from pathlib import Path
from difflib import SequenceMatcher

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

for folder in [INTERIM_DIR, REPORTS_DIR]:
    folder.mkdir(parents=True, exist_ok=True)


# =====================================================
# 2. ARABIC TEXT NORMALIZATION
# =====================================================

def normalize_arabic(text):

    text = str(text)

    # Remove Arabic diacritics
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)

    # Remove tatweel
    text = text.replace("ـ", "")

    # Normalize Arabic letters
    text = re.sub("[أإآ]", "ا", text)

    text = text.replace("ى", "ي")

    text = text.replace("ة", "ه")

    return text


# =====================================================
# 3. PLACE NAME NORMALIZATION
# =====================================================

def normalize_place(text):

    if pd.isna(text):
        return ""

    text = unicodedata.normalize("NFKC", str(text))

    text = normalize_arabic(text)

    text = text.lower().strip()

    # Remove reference markers
    text = re.sub(r"\[[^\]]*\]", "", text)

    # Replace punctuation with spaces
    text = re.sub(r"[-_,.]", " ", text)

    # Remove Governorate
    text = re.sub(r"\bgovernorate\b", "", text)

    # Remove Al and El prefixes
    text = re.sub(r"^(al|el)\s+", "", text)

    # Remove extra spaces
    text = re.sub(r"\s+", " ", text).strip()

    # Identify national series
    if text in [
        "national average",
        "national",
        "egypt"
    ]:

        return "national"

    return text


# =====================================================
# 4. SPLIT FAO SERIES NAME
# =====================================================

def split_series_name(series_name):

    parts = [
        part.strip()
        for part in series_name.split(",", 4)
    ]

    if len(parts) != 5:

        raise ValueError(
            f"Invalid series name: {series_name}"
        )

    country = parts[0]

    price_type = parts[1].upper()

    market = parts[2]

    commodity = parts[3]

    currency_unit = parts[4]

    # Extract currency and unit using Regex
    match = re.fullmatch(

        r"([A-Z]{3})\s*/\s*(.+)",

        currency_unit

    )

    if match is None:

        raise ValueError(
            f"Invalid currency/unit: {currency_unit}"
        )

    currency = match.group(1)

    unit = match.group(2).strip()

    if price_type not in ["RETAIL", "WHOLESALE"]:

        raise ValueError(
            f"Unknown price type: {price_type}"
        )

    return {

        "country": country,

        "price_type": price_type,

        "market": market,

        "commodity": commodity,

        "currency": currency,

        "unit": unit

    }


# =====================================================
# 5. UNIT STANDARDIZATION
# =====================================================

UNIT_CONVERSIONS = {

    "kg": ("kg", 1),

    "kilogram": ("kg", 1),

    "kilograms": ("kg", 1),

    "g": ("kg", 1000),

    "gram": ("kg", 1000),

    "ton": ("kg", 0.001),

    "tonne": ("kg", 0.001),

    "liter": ("liter", 1),

    "litre": ("liter", 1),

    "l": ("liter", 1),

    "ml": ("liter", 1000),

    "1 unit": ("unit", 1),

    "unit": ("unit", 1)

}


def standardize_unit(unit):

    key = str(unit).lower().strip()

    if key not in UNIT_CONVERSIONS:

        raise ValueError(
            f"Unsupported unit: {unit}"
        )

    standard_unit, factor = UNIT_CONVERSIONS[key]

    return standard_unit, factor


# =====================================================
# 6. PROCESS FAO TEXT
# =====================================================

def process_fao():

    print("\n" + "=" * 60)
    print("PROCESSING FAO SERIES NAMES")
    print("=" * 60)

    df = pd.read_csv(
        INTERIM_DIR / "fao_cleaned.csv"
    )

    original_count = len(df)

    # Extract unique series names
    unique_series = df["series_name"].drop_duplicates()

    records = []

    for series_name in unique_series:

        record = split_series_name(series_name)

        record["series_name"] = series_name

        records.append(record)

    breakdown = pd.DataFrame(records)

    # Save project-specific series breakdown table
    breakdown.to_csv(

        REPORTS_DIR / "series_name_breakdown.csv",

        index=False

    )

    # Attach extracted columns
    df = df.merge(

        breakdown,

        on="series_name",

        how="left",

        validate="many_to_one"

    )

    assert len(df) == original_count

    # Normalize market names
    df["market_normalized"] = df["market"].apply(
        normalize_place
    )

    # Normalize commodity names
    df["commodity_normalized"] = (

        df["commodity"]

        .str.lower()

        .str.strip()

        .str.replace(
            r"\s+",
            " ",
            regex=True
        )

    )

    # Keyword-based staple food feature
    df["is_staple_food"] = (

        df["commodity_normalized"]

        .str.contains(
            r"\b(?:rice|wheat|flour|sugar|bread|oil)\b",
            regex=True,
            na=False
        )

    )

    if not df["currency"].eq("EGP").all():

        raise ValueError(
            "Unexpected currency. Review before conversion."
        )

    # Preserve original price and unit
    df["original_price"] = df["price"]

    df["original_unit"] = df["unit"]

    conversions = df["unit"].apply(
        standardize_unit
    )

    df["standard_unit"] = conversions.map(
        lambda item: item[0]
    )

    df["conversion_factor"] = conversions.map(
        lambda item: item[1]
    )

    # Convert price per original unit
    # into price per standard unit
    df["standard_price"] = (

        df["price"] * df["conversion_factor"]

    )

    # Verify consistent unit within each commodity
    unit_counts = df.groupby(

        "commodity_normalized"

    )["standard_unit"].nunique()

    if (unit_counts > 1).any():

        raise ValueError(
            "Incompatible units found within a commodity."
        )

    # Build unit conversion report
    conversion_table = (

        df[[
            "commodity",
            "original_unit",
            "standard_unit",
            "conversion_factor"
        ]]

        .drop_duplicates()

        .sort_values("commodity")

    )

    conversion_table.to_csv(

        REPORTS_DIR / "unit_conversion_table.csv",

        index=False

    )

    df.to_csv(

        INTERIM_DIR / "fao_text_processed.csv",

        index=False

    )

    print("Original rows:", original_count)

    print("Processed rows:", len(df))

    print("Unique series:", len(breakdown))

    print(
        "Unique commodities:",
        df["commodity"].nunique()
    )

    print(
        "National records:",
        df["market_normalized"].eq("national").sum()
    )

    print(
        "Missing prices:",
        df["standard_price"].isna().sum()
    )

    print(
        "Numerical unit conversions:",
        df["conversion_factor"].ne(1).sum()
    )

    print("\nSeries name breakdown:")

    print(breakdown.to_string(index=False))

    print("\nUnit conversion table:")

    print(conversion_table.to_string(index=False))

    return df


# =====================================================
# 7. PROCESS WIKIPEDIA GOVERNORATE NAMES
# =====================================================

def process_wikipedia():

    print("\n" + "=" * 60)
    print("NORMALIZING GOVERNORATE NAMES")
    print("=" * 60)

    df = pd.read_csv(

        INTERIM_DIR / "wikipedia_cleaned.csv"

    )

    df["governorate_normalized"] = (

        df["governorate"].apply(normalize_place)

    )

    df["capital_normalized"] = (

        df["capital"].apply(normalize_place)

    )

    # Check that normalization does not create
    # duplicate governorate names
    if df["governorate_normalized"].duplicated().any():

        raise ValueError(
            "Duplicate normalized governorate names."
        )

    df.to_csv(

        INTERIM_DIR / "wikipedia_text_processed.csv",

        index=False

    )

    print("Governorates:", len(df))

    print(

        df[[
            "governorate",
            "governorate_normalized"
        ]].to_string(index=False)

    )

    return df


# =====================================================
# 8. FUZZY MATCHING
# =====================================================

def similarity_score(first, second):

    return round(

        SequenceMatcher(

            None,

            first,

            second

        ).ratio() * 100,

        2

    )


def match_market(market, governorates):

    normalized = normalize_place(market)

    threshold = config["cleaning"][
        "fuzzy_match_threshold"
    ]

    # National records are not governorates
    if normalized == "national":

        return {

            "market": market,

            "market_normalized": normalized,

            "matched_governorate": "national",

            "similarity_score": None,

            "match_method": "national",

            "review_required": False

        }

    # Exact normalized matching
    exact = governorates[

        governorates["governorate_normalized"]
        == normalized

    ]

    if not exact.empty:

        return {

            "market": market,

            "market_normalized": normalized,

            "matched_governorate":
                exact.iloc[0]["governorate"],

            "similarity_score": 100,

            "match_method": "exact",

            "review_required": False

        }

    # Fuzzy matching candidates
    candidates = []

    for _, row in governorates.iterrows():

        score = similarity_score(

            normalized,

            row["governorate_normalized"]

        )

        candidates.append(

            (row["governorate"], score)

        )

    best_name, best_score = max(

        candidates,

        key=lambda item: item[1]

    )

    if best_score >= threshold:

        method = "fuzzy_candidate"

    else:

        method = "unmatched"

    # Fuzzy candidates must be reviewed manually
    return {

        "market": market,

        "market_normalized": normalized,

        "matched_governorate": best_name,

        "similarity_score": best_score,

        "match_method": method,

        "review_required": True

    }


# =====================================================
# 9. GENERATE MARKET MATCH REVIEW
# =====================================================

def create_market_mapping(fao_df, wiki_df):

    print("\n" + "=" * 60)
    print("MARKET MATCHING")
    print("=" * 60)

    records = []

    for market in fao_df["market"].drop_duplicates():

        records.append(

            match_market(market, wiki_df)

        )

    mapping = pd.DataFrame(records)

    mapping.to_csv(

        REPORTS_DIR / "market_match_review.csv",

        index=False

    )

    print(mapping.to_string(index=False))

    print(
        "\nMarkets requiring review:",
        mapping["review_required"].sum()
    )

    return mapping


# =====================================================
# 10. TEST TEXT PROCESSING FUNCTIONS
# =====================================================

def test_functions():

    print("\n" + "=" * 60)
    print("TEXT PROCESSING TESTS")
    print("=" * 60)

    tests = []

    def check(name, result):

        tests.append({

            "test": name,

            "passed": bool(result)

        })

        print(

            name,

            ":",

            "PASSED" if result else "FAILED"

        )

    check(

        "Normalize Al-Giza",

        normalize_place("Al-Giza") == "giza"

    )

    check(

        "Normalize El Giza",

        normalize_place("El Giza") == "giza"

    )

    check(

        "Remove Governorate",

        normalize_place("Giza Governorate") == "giza"

    )

    check(

        "Remove footnotes",

        normalize_place("Cairo[1]") == "cairo"

    )

    check(

        "Normalize Arabic letters",

        normalize_arabic("أَسْوَان") == "اسوان"

    )

    check(

        "Identify National Average",

        normalize_place("National Average") == "national"

    )

    example = split_series_name(

        "Egypt, RETAIL, National Average, "
        "Rice (packaged), EGP/Kg"

    )

    check(

        "Extract commodity",

        example["commodity"] == "Rice (packaged)"

    )

    check(

        "Extract currency",

        example["currency"] == "EGP"

    )

    check(

        "Extract price type",

        example["price_type"] == "RETAIL"

    )

    check(

        "Normalize kg",

        standardize_unit("Kg") == ("kg", 1)

    )

    check(

        "Convert price per gram to price per kg",

        standardize_unit("g") == ("kg", 1000)

    )

    check(

        "Convert price per tonne to price per kg",

        standardize_unit("tonne") == ("kg", 0.001)

    )

    check(

        "Similarity score identical names",

        similarity_score("cairo", "cairo") == 100

    )

    results = pd.DataFrame(tests)

    results.to_csv(

        REPORTS_DIR / "text_processing_tests.csv",

        index=False

    )

    if not results["passed"].all():

        raise AssertionError(
            "One or more text processing tests failed."
        )

    print("\nAll text processing tests passed.")

    return len(results)


# =====================================================
# 11. GENERATE TEXT PROCESSING REPORT
# =====================================================

def generate_report(fao_df, wiki_df, mapping, tests):

    report_path = REPORTS_DIR / "text_processing_report.md"

    with open(

        report_path,

        "w",

        encoding="utf-8"

    ) as file:

        file.write("# Text Processing Report\n\n")

        file.write(
            "## Series Name Extraction\n\n"
        )

        file.write(
            f"- Processed records: {len(fao_df)}\n"
        )

        file.write(
            f"- Unique commodities: "
            f"{fao_df['commodity'].nunique()}\n"
        )

        file.write(
            "- Extracted country, price type, market, "
            "commodity, currency and unit.\n\n"
        )

        file.write(
            "## Unit Standardization\n\n"
        )

        file.write(
            "- Mass prices are standardized to EGP/kg.\n"
            "- Volume prices are standardized to EGP/liter.\n"
            "- Count prices are standardized to EGP/unit.\n"
            "- Mass, volume and count are not mixed.\n"
            "- Retail and wholesale remain separate.\n"
            "- Original prices and units are preserved.\n\n"
        )

        file.write(

            f"- Rows with non-identity conversion factors: "
            f"{fao_df['conversion_factor'].ne(1).sum()}\n\n"

        )

        file.write(
            "## Market Matching\n\n"
        )

        file.write(
            f"- Reference governorates: {len(wiki_df)}\n"
        )

        file.write(
            "- National series are marked as national "
            "and are not assigned to a governorate.\n"
        )

        file.write(

            f"- Markets requiring manual review: "
            f"{mapping['review_required'].sum()}\n\n"

        )

        file.write(
            "## Testing\n\n"
        )

        file.write(
            f"- Passed text processing tests: {tests}\n"
        )

    print("\nText processing report created successfully.")


# =====================================================
# 12. MAIN FUNCTION
# =====================================================

def main():

    print("=" * 60)

    print("EGYPTIAN FOOD PRICE MONITOR")

    print("STAGE 5: TEXT PROCESSING")

    print("=" * 60)

    tests = test_functions()

    fao_df = process_fao()

    wiki_df = process_wikipedia()

    mapping = create_market_mapping(

        fao_df,

        wiki_df

    )

    generate_report(

        fao_df,

        wiki_df,

        mapping,

        tests

    )

    print("\n" + "=" * 60)

    print("TEXT PROCESSING COMPLETED SUCCESSFULLY!")

    print("=" * 60)


if __name__ == "__main__":

    main()
