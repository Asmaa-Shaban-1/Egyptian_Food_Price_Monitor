"""Offline provenance regression tests using isolated synthetic response bytes."""

import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import requests

import download_fao


class SnapshotProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.raw = self.root / "data/raw/fao_api"
        self.folder = self.raw / "2026-12-09"
        self.folder.mkdir(parents=True)
        self.path = self.folder / "series_page_1.json"
        self.payload = {"count": 0, "results": [], "next": None}
        self.path.write_text(json.dumps(self.payload), encoding="utf-8")
        self.params = {"iso3_country_codes": "EGY"}
        self.url = requests.Request(
            "GET", download_fao.API + "FpmaSerie/", params=self.params
        ).prepare().url
        self.entry = {
            "file": self.path.relative_to(self.root).as_posix(),
            "source_url": self.url,
            "retrieved_at_utc": "2026-12-09T00:00:00+00:00",
            "sha256": hashlib.sha256(self.path.read_bytes()).hexdigest(),
            "rows": "0",
            "notes": "Synthetic test fixture; not a downloaded project snapshot",
        }
        self.main_manifest = self.root / "data/raw/MANIFEST.csv"
        self.candidate = self.root / "reports/fao_download_manifest.csv"
        self.write_manifest(self.main_manifest, [self.entry])
        for name, value in {
            "BASE_DIR": self.root,
            "RAW_DIR": self.raw,
            "RAW_MANIFEST": self.main_manifest,
            "CANDIDATE_MANIFEST": self.candidate,
        }.items():
            replacement = patch.object(download_fao, name, value)
            replacement.start()
            self.addCleanup(replacement.stop)
        no_network = patch.object(
            requests.sessions.Session, "get",
            side_effect=AssertionError("Network request during offline test"),
        )
        no_network.start()
        self.addCleanup(no_network.stop)

    @staticmethod
    def write_manifest(path, entries):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=download_fao.FIELDS)
            writer.writeheader()
            writer.writerows(entries)

    def get(self):
        return download_fao.Snapshot(offline=True).get(
            download_fao.API + "FpmaSerie/", self.path.name, self.params
        )

    def test_main_manifest_replays_cache_without_reports(self):
        self.assertFalse(self.candidate.exists())
        data, relative = self.get()
        self.assertEqual(data, self.payload)
        self.assertEqual(relative, self.entry["file"])

    def test_conflicting_report_cannot_replace_canonical_provenance(self):
        conflict = dict(self.entry, sha256="0" * 64)
        self.write_manifest(self.candidate, [conflict])
        with self.assertRaisesRegex(ValueError, "Conflicting FAO"):
            download_fao.Snapshot(offline=True)

    def test_modified_cached_bytes_are_rejected(self):
        self.path.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Modified snapshot"):
            self.get()

    def test_unregistered_cache_is_not_given_invented_provenance(self):
        self.write_manifest(self.main_manifest, [])
        with self.assertRaisesRegex(ValueError, "no retrieval provenance"):
            self.get()

    def test_changed_query_cannot_reuse_another_cached_response(self):
        with self.assertRaisesRegex(ValueError, "changed request"):
            download_fao.Snapshot(offline=True).get(
                download_fao.API + "FpmaSerie/", self.path.name,
                {"iso3_country_codes": "JOR"},
            )

    def test_missing_offline_page_is_rejected(self):
        with self.assertRaisesRegex(FileNotFoundError, "Missing cached"):
            download_fao.Snapshot(offline=True).get(
                download_fao.API + "FpmaSerie/", "missing_page.json", self.params
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
