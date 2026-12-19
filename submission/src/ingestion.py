
# =====================================================
# PROJECT: Egyptian Food Price Monitor
# STAGE 2: DATA INGESTION
# =====================================================

import csv
import json
import hashlib
import time
import argparse

from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse
from urllib.robotparser import RobotFileParser

import requests
import yaml
from bs4 import BeautifulSoup


# =====================================================
# 1. LOAD CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

with open(BASE_DIR / "config.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

RAW_DIR = BASE_DIR / config["paths"]["raw"]

FAO_DIR = BASE_DIR / config["sources"]["fao"]["directory"]

WB_DIR = RAW_DIR / "world_bank"

WIKI_DIR = RAW_DIR / "wikipedia"

MANIFEST_PATH = RAW_DIR / "MANIFEST.csv"

for folder in [FAO_DIR, WB_DIR, WIKI_DIR]:
    folder.mkdir(parents=True, exist_ok=True)


# =====================================================
# 2. REQUEST SETTINGS
# =====================================================

TIMEOUT = config["requests"]["timeout"]

MAX_RETRIES = config["requests"]["max_retries"]

EMAIL = config["requests"]["contact_email"]

HEADERS = {
    "User-Agent": (
        f"EgyptianFoodPriceMonitor/1.0 (Contact: {EMAIL})"
    )
}

session = requests.Session()
session.headers.update(HEADERS)

last_request = 0


# =====================================================
# 3. SHA256 HASH
# =====================================================

def calculate_sha256(file_path):

    return hashlib.sha256(
        file_path.read_bytes()
    ).hexdigest()


# =====================================================
# 4. MANIFEST
# =====================================================

MANIFEST_COLUMNS = [
    "file",
    "source_url",
    "retrieved_at_utc",
    "sha256",
    "rows",
    "notes"
]


def load_manifest():

    if not MANIFEST_PATH.exists():
        return {}

    with open(
        MANIFEST_PATH,
        encoding="utf-8",
        newline=""
    ) as file:

        return {
            row["file"]: row
            for row in csv.DictReader(file)
        }


manifest = load_manifest()


def save_manifest(
    file_path,
    source_url,
    rows,
    notes,
    retrieved_at=None
):

    relative_path = file_path.relative_to(
        BASE_DIR
    ).as_posix()

    file_hash = calculate_sha256(file_path)

    if relative_path in manifest:

        if manifest[relative_path]["sha256"] != file_hash:

            raise ValueError(
                f"Raw file was modified: {relative_path}"
            )

        return

    manifest[relative_path] = {
        "file": relative_path,
        "source_url": source_url,
        "retrieved_at_utc": retrieved_at or datetime.now(
            timezone.utc
        ).isoformat(),
        "sha256": file_hash,
        "rows": rows,
        "notes": notes
    }

    temp_path = MANIFEST_PATH.with_suffix(".tmp")

    with open(
        temp_path,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=MANIFEST_COLUMNS
        )

        writer.writeheader()
        writer.writerows(manifest.values())

    temp_path.replace(MANIFEST_PATH)


def verify_manifest(require_complete=False):

    if require_complete and not manifest:
        raise ValueError("Offline replay requires a non-empty raw MANIFEST.csv.")

    if require_complete:
        snapshots = {
            path.relative_to(BASE_DIR).as_posix()
            for path in RAW_DIR.rglob("*")
            if path.is_file() and path != MANIFEST_PATH
        }
        unregistered = snapshots - set(manifest)
        if unregistered:
            raise ValueError(
                f"Raw snapshots missing from manifest: {sorted(unregistered)}"
            )

    for relative_path, record in manifest.items():

        file_path = BASE_DIR / relative_path

        if not file_path.exists():
            raise FileNotFoundError(relative_path)

        if calculate_sha256(file_path) != record["sha256"]:

            raise ValueError(
                f"Hash verification failed: {relative_path}"
            )

    print(f"Manifest hash verification passed: {len(manifest)} files.")


# =====================================================
# 5. HTTP REQUESTS WITH RETRIES
# =====================================================

def get_request(url, params=None, delay=0):

    global last_request

    for attempt in range(1, MAX_RETRIES + 1):

        remaining = delay - (
            time.monotonic() - last_request
        )

        if remaining > 0:
            time.sleep(remaining)

        last_request = time.monotonic()

        try:

            response = session.get(
                url,
                params=params,
                timeout=TIMEOUT
            )

            response.raise_for_status()

            return response

        except requests.RequestException as error:

            print(
                f"Attempt {attempt}/{MAX_RETRIES} failed"
            )

            print(error)

            if attempt == MAX_RETRIES:
                raise

            time.sleep(2 ** attempt)


# =====================================================
# 6. FAO FILE INGESTION
# =====================================================

def collect_fao():

    print("\n" + "=" * 60)
    print("FAO DATA INGESTION")
    print("=" * 60)

    files = sorted(FAO_DIR.glob("*.csv"))

    if not files:

        raise FileNotFoundError(
            f"No FAO CSV files found in {FAO_DIR}"
        )

    total_rows = 0
    seen_series = set()

    for file_path in files:

        with open(
            file_path,
            encoding="utf-8-sig",
            newline=""
        ) as file:

            records = list(csv.reader(file))

        header_index = next(
            (
                index
                for index, row in enumerate(records)
                if "Date" in row
                and "iso3_country_code" in row
            ),
            None
        )

        if header_index is None:

            raise ValueError(
                f"Invalid FAO price file: {file_path.name}"
            )

        header = records[header_index]

        series_names = set(header) - {
            "Date", "iso3_country_code", ""
        }

        if seen_series.intersection(series_names):

            raise ValueError(
                f"Duplicate FAO series: {file_path.name}"
            )

        seen_series.update(series_names)

        rows = sum(
            1 for row in records[header_index + 1:]
            if any(cell.strip() for cell in row)
        )

        total_rows += rows

        save_manifest(
            file_path,
            config["sources"]["fao"]["url"],
            rows,
            "Original manual FPMA export; "
            "timestamp represents local registration"
        )

        print(f"{file_path.name}: {rows} rows")

    print("\nTotal FAO files:", len(files))

    print("Total FAO series:", len(seen_series))

    print("Total FAO rows:", total_rows)


# =====================================================
# 7. WORLD BANK API
# =====================================================

def iter_world_bank_pages(fetch_page, indicator, country, start_year, end_year):
    """Validate complete API paging; shared by ingestion and offline fixtures."""
    page = 1
    expected_metadata = None
    seen_keys = set()
    while True:
        data = fetch_page(page)
        if (not isinstance(data, list) or len(data) != 2
                or not isinstance(data[0], dict)
                or not isinstance(data[1], (list, type(None)))):
            raise ValueError("Invalid World Bank API response structure.")
        metadata, records = data[0], data[1] or []
        try:
            current_page = int(metadata["page"])
            pages = int(metadata["pages"])
            per_page = int(metadata["per_page"])
            total = int(metadata["total"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("Invalid World Bank pagination metadata.") from error
        if current_page != page or pages < 1 or per_page < 1 or total < 0:
            raise ValueError("Invalid page number or pagination bounds.")
        if pages != max(1, (total + per_page - 1) // per_page):
            raise ValueError("Page count does not reconcile with total/per_page.")
        page_metadata = (pages, per_page, total)
        if expected_metadata is None:
            expected_metadata = page_metadata
        elif expected_metadata != page_metadata:
            raise ValueError("Pagination metadata changed between API pages.")
        expected_rows = min(per_page, max(0, total - (page - 1) * per_page))
        if len(records) != expected_rows:
            raise ValueError(f"Incomplete World Bank page {page}.")
        for record in records:
            try:
                record_indicator = record["indicator"]["id"]
                record_country = record["countryiso3code"]
                year = int(record["date"])
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError("Invalid World Bank record keys.") from error
            if (record_indicator != indicator or record_country != country
                    or not int(start_year) <= year <= int(end_year)):
                raise ValueError("World Bank record is outside the requested scope.")
            key = (record_country, record_indicator, year)
            if key in seen_keys:
                raise ValueError(f"Duplicate World Bank business key: {key}")
            seen_keys.add(key)
        yield metadata, records
        if page == pages:
            if len(seen_keys) != total:
                raise ValueError("World Bank total record count does not reconcile.")
            break
        page += 1


def check_cached_world_bank_provenance(file_path, data, indicator, country,
                                       start_year, end_year, page):
    """Use the actual recorded request, not current configuration, for a cache."""
    relative_path = file_path.relative_to(BASE_DIR).as_posix()
    record = manifest.get(relative_path)
    if record is None:
        raise ValueError(f"Unregistered World Bank cache: {relative_path}")
    source = urlparse(record["source_url"])
    query = parse_qs(source.query)
    metadata = data[0]
    expected = {
        "format": "json", "date": f"{start_year}:{end_year}",
        "page": str(page), "per_page": str(metadata["per_page"])
    }
    if (not source.path.rstrip("/").endswith(
            f"/country/{country}/indicator/{indicator}")
            or any(query.get(key) != [value] for key, value in expected.items())
            or int(record["rows"]) != len(data[1] or [])):
        raise ValueError(f"World Bank cache provenance mismatch: {relative_path}")


def collect_world_bank(offline=False):
    print("\n" + "=" * 60 + "\nWORLD BANK API\n" + "=" * 60)
    settings = config["sources"]["world_bank"]
    country = settings["country"]
    start_year = config["date_range"]["start"][:4]
    end_year = config["date_range"]["end"][:4]
    date_window = f"{start_year}_{end_year}"
    for name, indicator in settings["indicators"].items():
        print(f"\nCollecting {name}")
        pending = {}

        def fetch_page(page):
            file_path = WB_DIR / f"{name}_{date_window}_page_{page}.json"
            if file_path.exists():
                data = json.loads(file_path.read_bytes())
                # Structural errors are handled before metadata is consumed.
                if not isinstance(data, list) or len(data) != 2 or not isinstance(data[0], dict):
                    raise ValueError(f"Invalid cached API response: {file_path.name}")
                check_cached_world_bank_provenance(
                    file_path, data, indicator, country, start_year, end_year, page
                )
                print(f"Using cached page {page}; original per_page={data[0].get('per_page')}")
                return data
            if offline:
                raise FileNotFoundError(f"Missing cached page: {file_path}")
            url = f"{settings['base_url']}/country/{country}/indicator/{indicator}"
            params = {
                "format": "json", "date": f"{start_year}:{end_year}",
                "per_page": settings["per_page"], "page": page
            }
            response = get_request(url, params)
            pending[page] = (file_path, response.content, response.url)
            return json.loads(response.content)

        total_rows = 0
        for metadata, records in iter_world_bank_pages(
                fetch_page, indicator, country, start_year, end_year):
            page = int(metadata["page"])
            if page in pending:
                file_path, content, source_url = pending.pop(page)
                with file_path.open("xb") as file:
                    file.write(content)
                save_manifest(file_path, source_url, len(records),
                              f"Indicator: {indicator}; Page: {page}")
            total_rows += len(records)
            print(f"Page {page}/{metadata['pages']}: {len(records)} records")
        print(f"Total {name} rows: {total_rows}")


# =====================================================
# 8. ROBOTS.TXT
# =====================================================

def check_robots_permission(url):

    parsed = urlparse(url)

    robots_url = (
        f"{parsed.scheme}://"
        f"{parsed.netloc}/robots.txt"
    )

    delay = max(
        1,
        config["sources"]["wikipedia"]["request_delay"]
    )

    response = get_request(
        robots_url,
        delay=delay
    )

    parser = RobotFileParser()

    parser.set_url(robots_url)

    parser.parse(response.text.splitlines())

    if not parser.can_fetch(
        "EgyptianFoodPriceMonitor",
        url
    ):

        raise PermissionError(
            "Wikipedia robots.txt disallows scraping."
        )

    print("Robots.txt permission: Allowed")

    return max(
        delay,
        parser.crawl_delay(
            "EgyptianFoodPriceMonitor"
        ) or 1
    )


# =====================================================
# 9. WIKIPEDIA SCRAPING
# =====================================================

def collect_wikipedia(offline=False):

    print("\n" + "=" * 60)
    print("WIKIPEDIA DATA")
    print("=" * 60)

    url = config["sources"]["wikipedia"]["url"]

    cached_pages = sorted(WIKI_DIR.glob("*.html"))
    file_path = cached_pages[-1] if cached_pages else WIKI_DIR / (
        f"egypt_governorates_{datetime.now(timezone.utc):%Y-%m-%d}.html"
    )

    if file_path.exists():

        content = file_path.read_bytes()

        print("Using cached Wikipedia page.")

    elif offline:

        raise FileNotFoundError(
            "Wikipedia cache is missing."
        )

    else:

        delay = check_robots_permission(url)

        time.sleep(delay)

        response = get_request(
            url,
            delay=delay
        )

        content = response.content

    soup = BeautifulSoup(content, "lxml")

    tables = soup.find_all("table")

    if not tables:
        raise ValueError("No HTML tables found.")

    row_count = sum(
        len(table.select("tr"))
        for table in tables
    )

    if not file_path.exists():

        with file_path.open("xb") as file:
            file.write(content)

    save_manifest(
        file_path,
        url,
        row_count,
        "Cached HTML; count includes all table rows"
    )

    print("HTML tables found:", len(tables))

    print("Wikipedia page saved successfully.")


# =====================================================
# 10. MAIN FUNCTION
# =====================================================

def main(offline=False):

    print("=" * 60)
    print("EGYPTIAN FOOD PRICE MONITOR")
    print("STAGE 2: DATA INGESTION")
    print("=" * 60)

    verify_manifest(require_complete=offline)

    # Independently fetched official API snapshots verify every original export.
    # Offline replay checks the existing manifest before accepting any raw input.
    from download_fao import main as verify_fao_download
    verify_fao_download(offline=offline)
    candidate_manifest = BASE_DIR / config["paths"]["reports"] / "fao_download_manifest.csv"
    with candidate_manifest.open(encoding="utf-8", newline="") as file:
        for record in csv.DictReader(file):
            save_manifest(
                BASE_DIR / record["file"], record["source_url"],
                int(record["rows"]), record["notes"],
                retrieved_at=record["retrieved_at_utc"]
            )

    collect_fao()

    collect_world_bank(offline=offline)

    collect_wikipedia(offline=offline)

    verify_manifest(require_complete=True)

    print("\n" + "=" * 60)
    print("INGESTION COMPLETED SUCCESSFULLY!")
    print("=" * 60)

    print("Manifest:", MANIFEST_PATH)


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--offline",
        action="store_true"
    )

    args = parser.parse_args()

    main(offline=args.offline)
