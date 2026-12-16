"""Download public FPMA data and verify the original file exports against it.

The raw chart exports remain untouched. Exact HTTP response bytes are cached in
data/raw/fao_api/<UTC date>/, and a separate candidate manifest is emitted for
ingestion to register in the main manifest. No retrieval time is invented for an
existing file: it must have its original candidate-manifest entry.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
import yaml

BASE_DIR = Path(__file__).resolve().parents[2]
CONFIG = yaml.safe_load((BASE_DIR / "config.yaml").read_text(encoding="utf-8"))
API = CONFIG["sources"]["fao"]["api_base_url"].rstrip("/") + "/"
RAW_DIR = BASE_DIR / CONFIG["paths"]["raw"] / "fao_api"
REPORTS_DIR = BASE_DIR / CONFIG["paths"]["reports"]
CANDIDATE_MANIFEST = REPORTS_DIR / "fao_download_manifest.csv"
RAW_MANIFEST = BASE_DIR / CONFIG["paths"]["raw"] / "MANIFEST.csv"
FIELDS = ["file", "source_url", "retrieved_at_utc", "sha256", "rows", "notes"]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_manifest(path):
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as stream:
        return {row["file"]: row for row in csv.DictReader(stream)}


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def original_exports():
    """Read source metadata without modifying, normalizing or filling raw files."""
    directory = BASE_DIR / CONFIG["sources"]["fao"]["directory"]
    result = []
    originals = read_manifest(BASE_DIR / CONFIG["paths"]["raw"] / "MANIFEST.csv")
    for path in sorted(directory.glob("*.csv")):
        relative = path.relative_to(BASE_DIR).as_posix()
        if relative not in originals or sha256(path) != originals[relative]["sha256"]:
            raise ValueError(f"Unregistered or modified original FAO export: {relative}")
        rows = list(csv.reader(io.StringIO(path.read_text(encoding="utf-8-sig"))))
        header_index = next(i for i, row in enumerate(rows) if "Date" in row and "iso3_country_code" in row)
        header = rows[header_index]
        date_index = header.index("Date")
        for value_index, label in enumerate(header):
            if label in {"", "Date", "iso3_country_code"}:
                continue
            country, price_type, market, commodity, unit = [part.strip() for part in label.split(",", 4)]
            observations = []
            for source_row, row in enumerate(rows[header_index + 1:], start=header_index + 2):
                if not any(cell.strip() for cell in row):
                    continue
                # The chart exports use US month/day/year, matching cleaning.py.
                date = datetime.strptime(row[date_index], "%m/%d/%Y").date().isoformat()
                value = row[value_index].strip() if value_index < len(row) else ""
                observations.append((source_row, date, None if value == "" else float(value)))
            result.append({"file": relative, "label": label, "country": country,
                           "price_type": price_type, "market": market, "commodity": commodity,
                           "unit": unit, "observations": observations})
    if not result:
        raise FileNotFoundError("No original FAO exports were found")
    return result


class Snapshot:
    def __init__(self, offline):
        self.offline = offline
        # The canonical raw manifest is sufficient to replay a saved release.
        # A report is reproducible output, so it must not be the only copy of
        # retrieval provenance needed by an offline rebuild.
        prefix = RAW_DIR.relative_to(BASE_DIR).as_posix() + "/"
        self.manifest = {
            name: entry for name, entry in read_manifest(RAW_MANIFEST).items()
            if name.startswith(prefix)
        }
        for name, entry in read_manifest(CANDIDATE_MANIFEST).items():
            if not name.startswith(prefix):
                raise ValueError(f"Non-FAO record in download provenance report: {name}")
            if name in self.manifest and self.manifest[name] != entry:
                raise ValueError(f"Conflicting FAO retrieval provenance: {name}")
            self.manifest[name] = entry
        if offline:
            folders = sorted(path for path in RAW_DIR.glob("*") if path.is_dir())
            if not folders:
                raise FileNotFoundError("FAO API cache missing; run python src/asmaa/download_fao.py online once")
            self.directory = folders[-1]
        else:
            self.directory = RAW_DIR / datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self.directory.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers["User-Agent"] = (
            "EgyptianFoodPriceMonitor/1.0 (public research; contact: "
            + CONFIG["requests"]["contact_email"] + ")"
        )

    def get(self, endpoint, filename, params=None):
        url = requests.Request("GET", endpoint, params=params).prepare().url
        if urlparse(url).hostname != "fpma.fao.org" or not url.startswith(API):
            raise ValueError("Unexpected FAO pagination URL")
        path = self.directory / filename
        relative = path.relative_to(BASE_DIR).as_posix()
        if path.exists():
            entry = self.manifest.get(relative)
            if entry is None:
                raise ValueError(f"Existing API snapshot has no retrieval provenance: {relative}")
            if sha256(path) != entry["sha256"] or entry["source_url"] != url:
                raise ValueError(f"Modified snapshot or changed request: {relative}")
            content = path.read_bytes()
        else:
            if self.offline:
                raise FileNotFoundError(f"Missing cached FAO response: {relative}")
            attempts = int(CONFIG["requests"]["max_retries"])
            for attempt in range(attempts):
                try:
                    response = self.session.get(url, timeout=CONFIG["requests"]["timeout"])
                    response.raise_for_status()
                    content = response.content
                    break
                except requests.RequestException:
                    if attempt + 1 == attempts:
                        raise
                    time.sleep(2 ** (attempt + 1))
            payload = json.loads(content)
            if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
                raise ValueError(f"Invalid FAO API response: {url}")
            # Capture only genuine post-response retrieval time, never file mtime.
            retrieved = datetime.now(timezone.utc).isoformat()
            with path.open("xb") as stream:
                stream.write(content)
            results = payload["results"]
            count = sum(len(item["datapoints"]) for item in results) if results and "datapoints" in results[0] else len(results)
            self.manifest[relative] = dict(file=relative, source_url=url, retrieved_at_utc=retrieved,
                                          sha256=sha256(path), rows=count,
                                          notes="Untouched public FPMA API HTTP response; code download")
            write_csv(CANDIDATE_MANIFEST, self.manifest.values(), FIELDS)
        data = json.loads(content)
        if not isinstance(data, dict) or not isinstance(data.get("results"), list):
            raise ValueError(f"Invalid cached API response: {relative}")
        return data, relative

    def pages(self, endpoint, prefix, params=None):
        page, seen, results = 1, set(), []
        expected_count = None
        while endpoint:
            data, raw_file = self.get(endpoint, f"{prefix}_page_{page}.json", params)
            if expected_count is None:
                expected_count = int(data["count"])
            if endpoint in seen:
                raise ValueError("Cyclic FAO pagination URL")
            seen.add(endpoint)
            results.extend((item, raw_file, i) for i, item in enumerate(data["results"]))
            endpoint, params = data.get("next"), None
            page += 1
        if len(results) != expected_count:
            raise ValueError(f"Incomplete FAO API pagination: {len(results)} != {expected_count}")
        return results


def main(offline=False, sample=None):
    exports = original_exports()
    cache = Snapshot(offline)
    catalog = cache.pages(API + "FpmaSerie/", "series_EGY", {"iso3_country_codes": "EGY"})
    selected = {}
    for export in exports:
        matches = [item for item, _, _ in catalog
                   if item.get("iso3_country_code") == "EGY"
                   and item.get("country_name") == export["country"]
                   and item.get("commodity_name") == export["commodity"]
                   and item.get("market_name") == export["market"]
                   and item.get("price_type") == export["price_type"]
                   and item.get("currency") + "/" + item.get("measure_unit_label") == export["unit"]
                   and any(period["period"] == "monthly" for period in item.get("periodicity", []))]
        if len(matches) != 1:
            raise ValueError(f"Expected one exact remote series for {export['label']}; found {len(matches)}")
        selected[matches[0]["uuid"]] = (export, matches[0])

    observations, comparison, series_summary = {}, [], []
    uuids = sorted(selected)
    for batch_number, start in enumerate(range(0, len(uuids), 4), start=1):
        batch = uuids[start:start + 4]
        records = cache.pages(API + "FpmaSeriePrice/", f"prices_batch_{batch_number}",
                              {"uuid__in": ",".join(batch), "periodicity": "monthly"})
        found = {item["uuid"] for item, _, _ in records}
        if found != set(batch):
            raise ValueError("Remote API omitted or added a requested series")
        for item, raw_file, record_index in records:
            uuid = item["uuid"]
            export, metadata = selected[uuid]
            points = {}
            for point_index, point in enumerate(item["datapoints"]):
                date = point["date"]
                if date in points or point.get("periodicity") != "monthly":
                    raise ValueError(f"Duplicate date or nonmonthly price in {uuid}")
                points[date] = (point.get("price_value"), point_index)
            observations[uuid] = points
            failures = 0
            for source_row, date, value in export["observations"]:
                remote, point_index = points.get(date, (None, ""))
                # A missing raw chart value may be represented by an absent API point.
                equal = (value is None and remote is None) or (
                    value is not None and remote is not None
                    and math.isclose(float(value), float(remote), rel_tol=1e-10, abs_tol=1e-8))
                failures += not equal
                comparison.append(dict(source_file=export["file"], source_row=source_row,
                                       series_uuid=uuid, date=date, original_price=value,
                                       api_price=remote, api_raw_file=raw_file,
                                       api_series_index=record_index, api_datapoint_index=point_index,
                                       status="PASSED" if equal else "FAILED"))
            series_summary.append(dict(series_name=export["label"], series_uuid=uuid,
                                       original_rows=len(export["observations"]),
                                       api_datapoints=len(points), failing_rows=failures))

    # Recreate the derived provenance report even when all responses were read
    # from cache and reports/ was initially absent.
    write_csv(CANDIDATE_MANIFEST, cache.manifest.values(), FIELDS)
    fields = ["source_file", "source_row", "series_uuid", "date", "original_price", "api_price",
              "api_raw_file", "api_series_index", "api_datapoint_index", "status"]
    write_csv(REPORTS_DIR / "fao_download_verification.csv", comparison, fields)
    write_csv(REPORTS_DIR / "fao_download_series.csv", series_summary,
              ["series_name", "series_uuid", "original_rows", "api_datapoints", "failing_rows"])
    failing = sum(row["status"] != "PASSED" for row in comparison)
    report = {
        "status": "PASSED" if failing == 0 else "FAILED", "mode": "OFFLINE" if offline else "ONLINE",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "snapshot": cache.directory.relative_to(BASE_DIR).as_posix(),
        "series_count": len(selected), "compared_original_rows": len(comparison),
        "failing_rows": failing,
        "method": "Exact series metadata match, then original chart date/price versus public API date/price",
        "provenance": "Original manual exports retained; remote API responses are independently downloaded by code",
        "api_docs": "https://fpma-documentation.web.app/docs/api-docs/series-price/",
        "candidate_manifest": CANDIDATE_MANIFEST.relative_to(BASE_DIR).as_posix(),
    }
    (REPORTS_DIR / "fao_download_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if sample:
        print("\nFirst verified remote records (the complete response is cached, not only this sample):")
        print(json.dumps(comparison[:sample], indent=2))
    if failing:
        raise ValueError(f"FAO chart export/API comparison failed for {failing} rows; inspect verification CSV")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Never access the network; verify saved API responses")
    parser.add_argument("--sample", type=int, default=None, help="Display N verified observations after full download/check")
    arguments = parser.parse_args()
    main(offline=arguments.offline, sample=arguments.sample)
