
# =====================================================
# PROJECT: Egyptian Food Price Monitor
# STAGE 8: DATA VALIDATION
# =====================================================

import hashlib
import sys
from pathlib import Path

import numpy as np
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

RAW_DIR = BASE_DIR / config["paths"]["raw"]

REPORTS_DIR = BASE_DIR / config["paths"]["reports"]

merge_audit = MergeAudit(REPORTS_DIR / "validation_merge_audit.csv", "Validation")

FINAL_DIR = BASE_DIR / config["paths"]["final"]

REPORTS_DIR.mkdir(parents=True, exist_ok=True)

validation_results = []

validation_failures = []


# =====================================================
# 2. VALIDATION HELPER
# =====================================================

def run_check(name, invalid_mask, df):

    invalid_mask = pd.Series(
        invalid_mask,
        index=df.index
    ).fillna(True).astype(bool)

    failing_rows = int(invalid_mask.sum())

    passed = failing_rows == 0

    validation_results.append({

        "check": name,

        "passed": passed,

        "failing_rows": failing_rows

    })

    if not passed:

        failed = df.loc[invalid_mask].copy()

        failed["failed_check"] = name

        validation_failures.append(failed)

    status = "PASSED" if passed else "FAILED"

    print(
        f"{name}: {status} "
        f"| Failing rows: {failing_rows}"
    )


# =====================================================
# 3. LOAD INTEGRATED DATA
# =====================================================

def load_data():

    df = pd.read_csv(

        INTERIM_DIR / "integrated_monthly_prices.csv"

    )

    print("\nIntegrated rows:", len(df))

    print("Integrated columns:", len(df.columns))

    return df


# =====================================================
# 4. VALIDATE IDs AND BUSINESS KEYS
# =====================================================

def validate_identifiers(df):

    # CHECK 1
    invalid_ids = (

        df["monthly_id"].isna()

        | df["monthly_id"].duplicated(keep=False)

    )

    run_check(

        "01 - Unique Monthly IDs",

        invalid_ids,

        df

    )

    # CHECK 2
    business_keys = [

        "iso3_country_code",

        "market_normalized",

        "month",

        "commodity",

        "price_type",

        "standard_unit"

    ]

    duplicates = (

        df.duplicated(

            subset=business_keys,

            keep=False

        )

        | df[business_keys].isna().any(axis=1)

    )

    run_check(

        "02 - Unique Business Keys",

        duplicates,

        df

    )

    # CHECK 3
    invalid_country = (

        df["iso3_country_code"]

        .ne(config["project"]["country_code"])

    )

    run_check(

        "03 - Valid Country Code",

        invalid_country,

        df

    )


# =====================================================
# 5. VALIDATE DATES
# =====================================================

def validate_dates(df):

    dates = pd.to_datetime(

        df["month"],

        format="%Y-%m",

        errors="coerce",

        utc=True

    )

    # CHECK 4
    invalid_dates = (

        dates.isna()

        | dates.dt.year.ne(df["year"])

        | dates.dt.month.ne(df["month_number"])

    )

    run_check(

        "04 - Valid Monthly Dates",

        invalid_dates,

        df

    )

    # CHECK 5
    start = pd.to_datetime(

        config["date_range"]["start"],

        utc=True

    )

    end = pd.to_datetime(

        config["date_range"]["end"],

        utc=True

    )

    outside_range = (

        dates.isna()

        | dates.lt(start)

        | dates.gt(end)

    )

    run_check(

        "05 - Dates Within Configured Range",

        outside_range,

        df

    )


# =====================================================
# 6. VALIDATE PRICES AND UNITS
# =====================================================

def validate_prices(df):

    prices = pd.to_numeric(

        df["median_price"],

        errors="coerce"

    )

    # CHECK 6
    invalid_prices = (

        prices.notna()

        & (

            prices.le(0)

            | ~np.isfinite(prices)

        )

    ) | (

        df["median_price"].notna()

        & prices.isna()

    )

    run_check(

        "06 - Positive Available Food Prices",

        invalid_prices,

        df

    )

    # CHECK 7
    invalid_types = (

        ~df["price_type"].isin([

            "RETAIL",

            "WHOLESALE"

        ])

    )

    run_check(

        "07 - Valid Price Types",

        invalid_types,

        df

    )

    # CHECK 8
    invalid_currency = (

        df["currency"].ne("EGP")

    )

    run_check(

        "08 - Valid Currency",

        invalid_currency,

        df

    )

    # CHECK 9
    unit_counts = (

        df.groupby("commodity")["standard_unit"]

        .transform("nunique")

    )

    invalid_units = (

        unit_counts.ne(1)

        | ~df["standard_unit"].isin([

            "kg",

            "liter",

            "unit"

        ])

    )

    run_check(

        "09 - Consistent Commodity Units",

        invalid_units,

        df

    )


# =====================================================
# 7. VALIDATE GEOGRAPHIC INFORMATION
# =====================================================

def validate_geography(df):

    # CHECK 10
    valid_national = (

        df["geographic_level"].eq("national")

        & df["governorate"].eq("national")

        & df["market_normalized"].eq("national")

        & df["geographic_merge_status"]

        .eq("national_not_applicable")

        & df["governorate_population"].isna()

    )

    valid_local = (

        df["geographic_level"].eq("governorate")

        & df["geographic_merge_status"].eq("both")

        & df["market_normalized"].ne("national")

    )

    run_check(

        "10 - Valid Geographic Classification",

        ~(valid_national | valid_local),

        df

    )

    # CHECK 11
    reference = pd.read_csv(

        FINAL_DIR / "governorates_reference.csv"

    )

    valid_names = set(

        reference["governorate"].dropna()

    )

    valid_names.add("national")

    invalid_names = (

        ~df["governorate"].isin(valid_names)

    )

    run_check(

        "11 - Valid Governorate Names",

        invalid_names,

        df

    )


# =====================================================
# 8. VALIDATE ECONOMIC DATA AND MISSING FLAGS
# =====================================================

def validate_economic_values(df):

    # CHECK 12
    exchange = pd.to_numeric(

        df["exchange_rate_egp_per_usd"],

        errors="coerce"

    )

    invalid_exchange = (

        exchange.notna()

        & (

            exchange.le(0)

            | ~np.isfinite(exchange)

        )

    ) | (

        df["exchange_rate_egp_per_usd"].notna()

        & exchange.isna()

    )

    run_check(

        "12 - Positive Available Exchange Rates",

        invalid_exchange,

        df

    )

    # CHECK 13
    missing_flag = (

        df["is_missing_price"]

        .astype(str)

        .str.lower()

    )

    invalid_flags = (

        ~missing_flag.isin(["true", "false"])

        | missing_flag.eq("true").ne(

            df["median_price"].isna()

        )

    )

    run_check(

        "13 - Correct Missing Price Flags",

        invalid_flags,

        df

    )


# =====================================================
# 9. VALIDATE YEAR-OVER-YEAR CALCULATIONS
# =====================================================

def validate_yoy(df):

    # CHECK 14

    keys = [

        "iso3_country_code",

        "market_normalized",

        "commodity",

        "price_type",

        "currency",

        "standard_unit",

        "year",

        "month_number"

    ]

    previous = df[keys + [

        "median_price",

        "monthly_id"

    ]].copy()

    previous["year"] += 1

    previous = previous.rename(columns={

        "median_price": "expected_previous_price",

        "monthly_id": "expected_previous_id"

    })

    audit = merge_audit.merge(

        df,

        previous,

        on=keys,

        how="left",

        validate="one_to_one",

        name="Validate previous-year price and row identifiers"

    )

    valid = (

        audit["median_price"].notna()

        & audit["expected_previous_price"].notna()

        & audit["expected_previous_price"].gt(0)

    )

    expected = pd.Series(

        np.nan,

        index=audit.index

    )

    expected.loc[valid] = (

        (

            audit.loc[valid, "median_price"]

            - audit.loc[valid, "expected_previous_price"]

        )

        / audit.loc[valid, "expected_previous_price"]

        * 100

    ).round(2)

    correct_yoy = np.isclose(

        audit["yoy_change_pct"],

        expected,

        atol=0.000001,

        rtol=0,

        equal_nan=True

    )

    correct_previous = np.isclose(

        audit["previous_year_price"],

        audit["expected_previous_price"],

        equal_nan=True

    )

    correct_ids = (

        audit["previous_year_monthly_id"]

        .fillna("")

        .eq(

            audit["expected_previous_id"].fillna("")

        )

    )

    run_check(

        "14 - Correct YoY Calculations",

        ~(correct_yoy & correct_previous & correct_ids),

        audit

    )


# =====================================================
# 10. VALIDATE ROW RECONCILIATION
# =====================================================

def validate_row_counts(df):
    """Reconcile each source by provenance keys, including every rejected row."""
    from collections import Counter

    monthly = pd.read_csv(INTERIM_DIR / "monthly_prices_transformed.csv")
    specifications = [
        ("FAO", "fao", ["source_file", "source_row", "series_name"]),
        ("World Bank", "world_bank", ["source_file", "source_record_index"]),
        ("Wikipedia", "wikipedia", ["source_file", "source_table", "source_row"]),
    ]
    records, invalid = [], []
    for name, stem, keys in specifications:
        raw = pd.read_csv(INTERIM_DIR / f"{stem}_profiled.csv")
        cleaned = pd.read_csv(INTERIM_DIR / f"{stem}_cleaned.csv")
        rejected = pd.read_csv(BASE_DIR / config["paths"]["rejected"] / f"{stem}_rejected.csv")
        key_counts = lambda frame: Counter(frame[keys].itertuples(index=False, name=None))
        raw_keys, clean_keys, rejected_keys = (key_counts(frame) for frame in [raw, cleaned, rejected])
        partition_valid = (
            raw_keys == clean_keys + rejected_keys
            and not (set(clean_keys) & set(rejected_keys))
        )
        reasons_valid = (
            "reject_reason" in rejected.columns
            and rejected["reject_reason"].fillna("").astype(str).str.strip().ne("").all()
        )
        counts_valid = len(raw) == len(cleaned) + len(rejected)
        if stem == "fao":
            counts_valid = counts_valid and len(monthly) == len(df) and df["observation_count"].sum() == len(cleaned)
        records.append({
            "source": name, "raw_rows": len(raw), "cleaned_rows": len(cleaned),
            "rejected_rows": len(rejected), "source_key_partition_valid": partition_valid,
            "rejection_reasons_present": bool(reasons_valid),
            "monthly_rows": len(monthly) if stem == "fao" else None,
            "integrated_rows": len(df) if stem == "fao" else None,
        })
        invalid.append(not (counts_valid and partition_valid and reasons_valid))
    run_check("15 - Row Count Reconciliation", invalid, pd.DataFrame(records))


# =====================================================
# 11. VALIDATE SOURCE TRACEABILITY
# =====================================================

def validate_traceability(df):
    """Check the full raw CSV -> cleaned value -> monthly business-key chain."""
    import csv
    import sys
    from datetime import datetime, timezone
    from importlib import import_module

    source_path = str(BASE_DIR / "src")
    if source_path not in sys.path:
        sys.path.insert(0, source_path)
    text = import_module("youssef.text_processing")
    trace = pd.read_csv(REPORTS_DIR / "monthly_source_trace.csv")
    cleaned = pd.read_csv(INTERIM_DIR / "fao_cleaned.csv")
    processed = pd.read_csv(INTERIM_DIR / "fao_text_processed.csv")
    changes = pd.read_csv(REPORTS_DIR / "cleaning_row_trace.csv")
    keys = ["source_file", "source_row", "series_name"]
    errors = {row_id: set() for row_id in df["monthly_id"]}

    def source_key(row):
        number = int(row["source_row"])
        if float(row["source_row"]) != number:
            raise ValueError("Noninteger source row")
        return str(row["source_file"]), number, str(row["series_name"])

    def same_number(left, right):
        try:
            a = np.nan if pd.isna(left) else float(left)
            b = np.nan if pd.isna(right) else float(right)
            return bool(np.isclose(a, b, rtol=1e-9, atol=1e-8, equal_nan=True))
        except (TypeError, ValueError):
            return False

    def fail(row_id, reason):
        if row_id in errors:
            errors[row_id].add(reason)
        else:
            for messages in errors.values():
                messages.add(reason)

    try:
        clean_lookup = {source_key(row): row for row in cleaned.to_dict("records")}
        processed_lookup = {source_key(row): row for row in processed.to_dict("records")}
        trace_keys = [source_key(row) for row in trace.to_dict("records")]
        structure_valid = (
            len(clean_lookup) == len(cleaned) == len(processed_lookup) == len(processed) == len(trace)
            and set(trace_keys) == set(clean_lookup) == set(processed_lookup)
            and len(set(trace_keys)) == len(trace_keys)
            and trace["monthly_id"].isin(df["monthly_id"]).all()
            and not df["monthly_id"].duplicated().any()
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        structure_valid = False
    if not structure_valid:
        run_check("16 - Source Traceability", [True] * len(df), df)
        return

    monthly_lookup = df.set_index("monthly_id", drop=False).to_dict("index")
    step_lookup = {}
    for row in changes.loc[changes["source"].eq("FAO")].to_dict("records"):
        step_lookup.setdefault((str(row["source_file"]), int(row["source_row"])), set()).add(row["step"])
    raw_cache, monthly_prices = {}, {}
    fao_dir = (BASE_DIR / config["sources"]["fao"]["directory"]).resolve()
    for row in trace.to_dict("records"):
        row_id = row["monthly_id"]
        filename, source_row, series_name = source_key(row)
        original = clean_lookup[(filename, source_row, series_name)]
        normalized = processed_lookup[(filename, source_row, series_name)]
        target = monthly_lookup[row_id]
        try:
            if filename not in raw_cache:
                path = (fao_dir / filename).resolve()
                if path.parent != fao_dir:
                    raise ValueError("Source path leaves FAO raw directory")
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    rows = list(csv.reader(stream))
                header_index = next(i for i, cells in enumerate(rows) if "Date" in cells and "iso3_country_code" in cells)
                raw_cache[filename] = rows[header_index], rows
            header, raw_rows = raw_cache[filename]
            if source_row < 2 or source_row > len(raw_rows):
                raise ValueError("Source row does not exist")
            cells = raw_rows[source_row - 1]
            raw_date = cells[header.index("Date")]
            raw_price = cells[header.index(series_name)].strip()
            raw_price = np.nan if raw_price == "" else float(raw_price)
            date = datetime.strptime(raw_date, "%m/%d/%Y").replace(tzinfo=timezone.utc)
            metadata = text.split_series_name(series_name)
            unit, factor = text.standardize_unit(metadata["unit"])
            standard_price = raw_price * factor
            identity = {
                "iso3_country_code": config["project"]["country_code"],
                "country": metadata["country"], "month": date.strftime("%Y-%m"),
                "market_normalized": text.normalize_place(metadata["market"]),
                "commodity": metadata["commodity"], "price_type": metadata["price_type"],
                "currency": metadata["currency"], "standard_unit": unit,
            }
            if any(str(target[column]) != str(value) for column, value in identity.items()):
                fail(row_id, "Raw observation belongs to a different monthly business key")
            if int(target["year"]) != date.year or int(target["month_number"]) != date.month:
                fail(row_id, "Raw calendar month/year does not match the monthly row")
            dates_match = (
                str(row["original_date"]) == raw_date
                and str(original["original_date"]) == raw_date
                and str(normalized["original_date"]) == raw_date
                and pd.to_datetime(original["Date"], utc=True) == pd.Timestamp(date)
                and pd.to_datetime(normalized["Date"], utc=True) == pd.Timestamp(date)
            )
            if not dates_match:
                fail(row_id, "Original or cleaned date differs from the raw CSV")
            original_values = [row["original_price"], original["price"], normalized["price"], normalized["original_price"]]
            if not all(same_number(value, raw_price) for value in original_values):
                fail(row_id, "Original/cleaned price differs from the raw CSV")
            if not same_number(row["standard_price"], standard_price) or not same_number(normalized["standard_price"], standard_price):
                fail(row_id, "Standard price differs from the source price and unit factor")
            if str(row["original_unit"]) != metadata["unit"] or str(normalized["original_unit"]) != metadata["unit"]:
                fail(row_id, "Original unit differs from the raw series header")
            if str(normalized["standard_unit"]) != unit or not same_number(normalized["conversion_factor"], factor):
                fail(row_id, "Unit conversion provenance is inconsistent")
            required_steps = {"Convert date to UTC"}
            if not cells[header.index("iso3_country_code")].strip():
                required_steps.add("Fill country code")
            if pd.isna(raw_price):
                required_steps.add("Flag missing price")
            if str(original["is_outlier"]).lower() == "true":
                required_steps.add("Flag IQR outlier")
            if not required_steps.issubset(step_lookup.get((filename, source_row), set())):
                fail(row_id, "A cleaning step is missing from the row-level change trace")
            monthly_prices.setdefault(row_id, []).append(standard_price)
        except (OSError, KeyError, IndexError, StopIteration, TypeError, ValueError, OverflowError) as error:
            fail(row_id, "Raw-source lookup failed: " + str(error))

    for row_id, target in monthly_lookup.items():
        prices = monthly_prices.get(row_id, [])
        available = [value for value in prices if pd.notna(value)]
        median = float(np.median(available)) if available else np.nan
        if len(prices) != target["observation_count"] or not same_number(median, target["median_price"]):
            fail(row_id, "Monthly count/median does not reconcile with its raw-source observations")
    audit = df.copy()
    audit["trace_error"] = audit["monthly_id"].map(lambda row_id: "; ".join(sorted(errors[row_id])))
    run_check("16 - Source Traceability", audit["trace_error"].ne(""), audit)


# =====================================================
# 12. VALIDATE ECONOMIC CONSISTENCY
# =====================================================

def validate_economic_consistency(df):

    # CHECK 17

    yearly = pd.read_csv(

        INTERIM_DIR / "world_bank_yearly.csv"

    )

    yearly = yearly.rename(columns={

        "inflation_pct": "expected_inflation",

        "exchange_rate_egp_per_usd":

            "expected_exchange_rate"

    })

    audit = merge_audit.merge(

        df,

        yearly,

        on=["iso3_country_code", "year"],

        how="left",

        validate="many_to_one",

        indicator="expected_merge_status",

        name="Validate annual economic indicator consistency"

    )

    inflation_correct = np.isclose(

        audit["inflation_pct"],

        audit["expected_inflation"],

        equal_nan=True

    )

    exchange_correct = np.isclose(

        audit["exchange_rate_egp_per_usd"],

        audit["expected_exchange_rate"],

        equal_nan=True

    )

    expected_available = (

        audit["expected_inflation"].notna()

        & audit["expected_exchange_rate"].notna()

    )

    actual_available = (

        audit["economic_data_available"]

        .astype(str)

        .str.lower()

        .eq("true")

    )

    status_correct = (

        audit["economic_merge_status"].astype(str)

        .eq(audit["expected_merge_status"].astype(str))

    )

    invalid = ~(

        inflation_correct

        & exchange_correct

        & expected_available.eq(actual_available)

        & status_correct

    )

    run_check(

        "17 - Economic Indicators Consistency",

        invalid,

        audit

    )


# =====================================================
# 13. VERIFY RAW FILE HASHES
# =====================================================

def verify_raw_files():

    # CHECK 18

    manifest = pd.read_csv(

        RAW_DIR / "MANIFEST.csv"

    )

    if manifest.empty:

        raise ValueError("Manifest is empty.")

    records = []

    for _, row in manifest.iterrows():

        file_path = BASE_DIR / row["file"]

        exists = file_path.is_file()

        actual_hash = None

        if exists:

            actual_hash = hashlib.sha256(

                file_path.read_bytes()

            ).hexdigest()

        records.append({

            "file": row["file"],

            "expected_sha256": row["sha256"],

            "actual_sha256": actual_hash,

            "exists": exists,

            "hash_valid":

                exists and actual_hash == row["sha256"]

        })

    audit = pd.DataFrame(records)

    audit.to_csv(

        REPORTS_DIR / "raw_hash_verification.csv",

        index=False

    )

    run_check(

        "18 - Raw Files SHA256 Verification",

        ~audit["hash_valid"],

        audit

    )


# =====================================================
# 14. GENERATE VALIDATION REPORTS
# =====================================================

def generate_reports(df):

    results = pd.DataFrame(validation_results)

    results.to_csv(

        REPORTS_DIR / "validation_results.csv",

        index=False

    )

    if validation_failures:

        failures = pd.concat(

            validation_failures,

            ignore_index=True

        )

    else:

        failures = pd.DataFrame(

            columns=["monthly_id", "failed_check"]

        )

    failures.to_csv(

        REPORTS_DIR / "validation_failures.csv",

        index=False

    )

    total = len(results)

    passed = int(results["passed"].sum())

    failed = total - passed

    report_path = (

        REPORTS_DIR / "validation_report.md"

    )

    with open(

        report_path,

        "w",

        encoding="utf-8"

    ) as file:

        file.write("# Data Validation Report\n\n")

        file.write(

            "Project: Egyptian Food Price Monitor\n\n"

        )

        file.write("## Dataset Summary\n\n")

        file.write(

            f"- Rows: {len(df)}\n"

            f"- Columns: {len(df.columns)}\n"

            f"- Total validation checks: {total}\n"

            f"- Passed checks: {passed}\n"

            f"- Failed checks: {failed}\n\n"

        )

        file.write("## Validation Results\n\n")

        file.write(

            "| Check | Status | Failing Rows |\n"

            "|---|---|---:|\n"

        )

        for _, row in results.iterrows():

            status = (

                "PASSED"

                if row["passed"]

                else "FAILED"

            )

            file.write(

                f"| {row['check']} | {status} | "

                f"{row['failing_rows']} |\n"

            )

        file.write("\n## Known Data Limitations\n\n")

        file.write(

            "- Missing food prices are preserved.\n"

            "- Potential outliers are flagged, not deleted.\n"

            "- Annual economic indicators may be unavailable "

            "for recent years.\n"

            "- National prices are not attributed "

            "to individual governorates.\n"

        )

        file.write("\n## Final Status\n\n")

        file.write(

            "PASSED\n"

            if failed == 0

            else "FAILED - Review required.\n"

        )

        file.write("\n## Validation Merge Audit\n\n"
                   "[Validation merge audit](validation_merge_audit.csv) records the independently recomputed "
                   "previous-year and economic-reference joins, with declared cardinality, match counts "
                   "and input/output row counts.\n")

    print("\n" + "=" * 60)

    print("VALIDATION SUMMARY")

    print("=" * 60)

    print("Total checks:", total)

    print("Passed checks:", passed)

    print("Failed checks:", failed)

    print("Report:", report_path)

    if failed > 0:

        raise ValueError(

            "Validation failed. "

            "Review validation_failures.csv."

        )

    return passed


# =====================================================
# 15. MAIN FUNCTION
# =====================================================

def main():

    merge_audit.reset()

    validation_results.clear()

    validation_failures.clear()

    print("=" * 60)

    print("EGYPTIAN FOOD PRICE MONITOR")

    print("STAGE 8: DATA VALIDATION")

    print("=" * 60)

    df = load_data()

    validate_identifiers(df)

    validate_dates(df)

    validate_prices(df)

    validate_geography(df)

    validate_economic_values(df)

    validate_yoy(df)

    validate_row_counts(df)

    validate_traceability(df)

    validate_economic_consistency(df)

    verify_raw_files()

    generate_reports(df)

    print("\n" + "=" * 60)

    print("DATA VALIDATION COMPLETED SUCCESSFULLY!")

    print("=" * 60)


if __name__ == "__main__":

    main()
