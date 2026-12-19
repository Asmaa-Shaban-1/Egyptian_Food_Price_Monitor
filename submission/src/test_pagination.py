"""Offline production-pagination checks; optional --live makes uncached requests."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from unittest.mock import Mock, patch

import requests

import ingestion
from ingestion import config, get_request, iter_world_bank_pages

BASE_DIR = Path(__file__).resolve().parent.parent
REPORTS_DIR = BASE_DIR / config["paths"]["reports"]


def build_pages(records, per_page=5):
    """Deterministic in-memory fixtures derived from an untouched raw response."""
    pages = (len(records) + per_page - 1) // per_page
    return [
        [{"page": page, "pages": pages, "per_page": per_page,
          "total": len(records)},
         deepcopy(records[(page - 1) * per_page:page * per_page])]
        for page in range(1, pages + 1)
    ]


def consume(pages, indicator):
    requested = []

    def fetch(page):
        requested.append(page)
        return deepcopy(pages[page - 1])

    output = list(iter_world_bank_pages(
        fetch, indicator, config["sources"]["world_bank"]["country"],
        config["date_range"]["start"][:4], config["date_range"]["end"][:4]
    ))
    if requested != list(range(1, len(pages) + 1)):
        raise AssertionError(f"Incorrect pages requested: {requested}")
    return output


def must_reject(pages, indicator):
    try:
        consume(pages, indicator)
    except ValueError:
        return
    raise AssertionError("Malformed pagination was accepted.")


def main(live=False):
    settings = config["sources"]["world_bank"]
    start_year = config["date_range"]["start"][:4]
    end_year = config["date_range"]["end"][:4]
    results = []

    def check(name, action, **details):
        action()
        results.append({"test": name, "status": "PASSED", **details})
        print(f"PASSED: {name}")

    for name, indicator in settings["indicators"].items():
        source_dir = BASE_DIR / config["paths"]["raw"] / "world_bank"
        raw_pages = sorted(source_dir.glob(
            f"{name}_{start_year}_{end_year}_page_*.json"
        ), key=lambda path: int(path.stem.rsplit("_", 1)[1]))
        records = [record for path in raw_pages
                   for record in (json.loads(path.read_bytes())[1] or [])]
        if len(records) < 6:
            raise ValueError("At least six cached records are needed to exercise pagination.")
        pages = build_pages(records)
        check(f"{name}: multi-page offline fixture and stop condition",
              lambda: consume(pages, indicator), mode="offline_fixture",
              fixture_pages=len(pages), fixture_per_page=5,
              total_records=len(records),
              source_files=[path.relative_to(BASE_DIR).as_posix() for path in raw_pages],
              source_sha256=[hashlib.sha256(path.read_bytes()).hexdigest() for path in raw_pages])

        invalid = deepcopy(pages)
        invalid[1][0]["page"] = 1
        check(f"{name}: rejects repeated page number",
              lambda: must_reject(invalid, indicator))
        invalid = deepcopy(pages)
        invalid[-1][1].pop()
        check(f"{name}: rejects incomplete final page",
              lambda: must_reject(invalid, indicator))
        invalid = deepcopy(pages)
        invalid[1][1][0] = deepcopy(invalid[0][1][0])
        check(f"{name}: rejects duplicate business key across pages",
              lambda: must_reject(invalid, indicator))
        for field, value in [("countryiso3code", "XXX"), ("date", "1900")]:
            invalid = deepcopy(pages)
            invalid[0][1][0][field] = value
            check(f"{name}: rejects out-of-scope {field}",
                  lambda: must_reject(invalid, indicator))
        invalid = deepcopy(pages)
        invalid[0][1][0]["indicator"]["id"] = "WRONG.INDICATOR"
        check(f"{name}: rejects wrong indicator",
              lambda: must_reject(invalid, indicator))
        invalid = deepcopy(pages)
        invalid[1][0]["per_page"] += 1
        check(f"{name}: rejects changing metadata",
              lambda: must_reject(invalid, indicator))
        invalid = deepcopy(pages)
        invalid[0][0]["pages"] += 1
        check(f"{name}: rejects inconsistent page count and total",
              lambda: must_reject(invalid, indicator))

        if live:
            url = (f"{settings['base_url']}/country/{settings['country']}"
                   f"/indicator/{indicator}")

            def fetch(page):
                return get_request(url, {
                    "format": "json", "date": f"{start_year}:{end_year}",
                    "per_page": 5, "page": page
                }).json()

            observed = list(iter_world_bank_pages(
                fetch, indicator, settings["country"], start_year, end_year
            ))
            if len(observed) < 2:
                raise AssertionError("Live request did not exercise multiple pages.")
            results.append({
                "test": f"{name}: live pagination", "status": "PASSED",
                "mode": "live_uncached", "pages": len(observed),
                "records": sum(len(rows) for _, rows in observed)
            })

    def retry_then_success():
        response = Mock()
        response.raise_for_status.return_value = None
        with patch.object(ingestion.session, "get", side_effect=[
                requests.Timeout("simulated timeout"), response]) as fake_get, \
                patch.object(ingestion.time, "sleep") as fake_sleep:
            actual = get_request("https://example.invalid/offline-fixture")
            if actual is not response or fake_get.call_count != 2:
                raise AssertionError("Timeout was not retried successfully.")
            if fake_get.call_args.kwargs["timeout"] != config["requests"]["timeout"]:
                raise AssertionError("Configured timeout was not passed to requests.")
            fake_sleep.assert_called_with(2)

    def retry_exhaustion():
        with patch.object(ingestion.session, "get", side_effect=requests.Timeout(
                "simulated persistent timeout")) as fake_get, \
                patch.object(ingestion.time, "sleep"):
            try:
                get_request("https://example.invalid/offline-fixture")
            except requests.Timeout:
                if fake_get.call_count != config["requests"]["max_retries"]:
                    raise AssertionError("Incorrect maximum retry count.")
                return
            raise AssertionError("An exhausted request was accepted.")

    check("HTTP timeout retry with exponential wait and configured timeout", retry_then_success)
    check("HTTP retry exhaustion raises instead of continuing", retry_exhaustion)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output = REPORTS_DIR / "pagination_test.json"
    output.write_text(json.dumps({
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "offline_fixtures_and_live" if live else "offline_fixtures",
        "notes": "Fixtures re-page saved records in memory; they are not downloaded API snapshots. Raw files are unchanged.",
        "passed": len(results), "results": results
    }, indent=2), encoding="utf-8")
    print(f"All {len(results)} checks passed. Report: {output}")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true",
                        help="Also request real API pages; never writes to raw.")
    main(live=parser.parse_args().live)
