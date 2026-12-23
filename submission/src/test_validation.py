"""Offline regression tests for source provenance and three-source reconciliation.

Mutations are made in memory or a temporary copy. Submitted raw files and
pipeline outputs are never edited by these tests.
"""
import csv
import io
from contextlib import redirect_stdout
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import validation as production


class SourceValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = production.BASE_DIR
        cls.read_csv = staticmethod(production.pd.read_csv)
        cls.final = cls.read_csv(cls.root / "data/interim/integrated_monthly_prices.csv")
        cls.trace = cls.read_csv(cls.root / "reports/monthly_source_trace.csv")
        cls.cleaned = cls.read_csv(cls.root / "data/interim/fao_cleaned.csv")
        cls.changes = cls.read_csv(cls.root / "reports/cleaning_row_trace.csv")

    def run_check(self, function, overrides=None):
        overrides = overrides or {}
        def read(path, *args, **kwargs):
            name = Path(path).name
            if name in overrides:
                return overrides[name].copy(deep=True)
            return self.read_csv(path, *args, **kwargs)
        production.validation_results.clear()
        production.validation_failures.clear()
        with patch.object(production.pd, "read_csv", side_effect=read), redirect_stdout(io.StringIO()):
            function(self.final.copy(deep=True))
        return production.validation_results[-1]

    def trace_result(self, trace=None, **overrides):
        if trace is not None:
            overrides["monthly_source_trace.csv"] = trace
        return self.run_check(production.validate_traceability, overrides)

    def test_01_original_trace_passes(self):
        self.assertTrue(self.trace_result()["passed"])

    def test_02_swapped_monthly_ids_fail(self):
        trace = self.trace.copy()
        trace.loc[[0, 1], "monthly_id"] = trace.loc[[1, 0], "monthly_id"].to_numpy()
        result = self.trace_result(trace)
        self.assertFalse(result["passed"])
        self.assertEqual(result["failing_rows"], 2)

    def test_03_changed_original_price_fails(self):
        trace = self.trace.copy()
        trace.loc[0, "original_price"] = 999999.0
        self.assertFalse(self.trace_result(trace)["passed"])

    def test_04_changed_original_date_fails(self):
        trace = self.trace.copy()
        trace.loc[0, "original_date"] = "01/01/1900"
        self.assertFalse(self.trace_result(trace)["passed"])

    def test_05_changed_standard_price_fails(self):
        trace = self.trace.copy()
        trace.loc[0, "standard_price"] = 999999.0
        self.assertFalse(self.trace_result(trace)["passed"])

    def test_06_changed_source_row_fails(self):
        trace = self.trace.copy()
        trace.loc[0, "source_row"] = 1
        self.assertFalse(self.trace_result(trace)["passed"])

    def test_07_changed_unit_fails(self):
        trace = self.trace.copy()
        trace.loc[0, "original_unit"] = "tonne"
        self.assertFalse(self.trace_result(trace)["passed"])

    def test_08_missing_cleaning_step_fails(self):
        row = self.trace.iloc[0]
        mask = (self.changes["source_file"].eq(row["source_file"])
                & self.changes["source_row"].eq(row["source_row"])
                & self.changes["step"].eq("Convert date to UTC"))
        self.assertTrue(mask.any())
        result = self.trace_result(**{"cleaning_row_trace.csv": self.changes.loc[~mask]})
        self.assertFalse(result["passed"])

    def test_09_dropped_trace_row_fails(self):
        self.assertFalse(self.trace_result(self.trace.iloc[1:])["passed"])

    def test_10_changed_cleaned_price_fails(self):
        cleaned = self.cleaned.copy()
        cleaned.loc[0, "price"] = 999999.0
        self.assertFalse(self.trace_result(**{"fao_cleaned.csv": cleaned})["passed"])

    def mutate_raw_copy(self, column, replacement):
        row = self.trace.iloc[0]
        original = self.root / production.config["sources"]["fao"]["directory"]
        with tempfile.TemporaryDirectory(prefix="food_price_validation_") as temp:
            directory = Path(temp).resolve()
            for file in original.glob("*.csv"):
                shutil.copy2(file, directory / file.name)
            path = directory / row["source_file"]
            with path.open(encoding="utf-8-sig", newline="") as stream:
                records = list(csv.reader(stream))
            header = next(cells for cells in records if "Date" in cells and "iso3_country_code" in cells)
            field = row["series_name"] if column == "price" else "Date"
            records[int(row["source_row"]) - 1][header.index(field)] = replacement
            with path.open("w", encoding="utf-8", newline="") as stream:
                csv.writer(stream).writerows(records)
            with patch.dict(production.config["sources"]["fao"], {"directory": str(directory)}):
                return self.trace_result()

    def test_11_changed_physical_raw_price_fails(self):
        self.assertFalse(self.mutate_raw_copy("price", "999999")["passed"])

    def test_12_changed_physical_raw_date_fails(self):
        self.assertFalse(self.mutate_raw_copy("date", "01/01/1900")["passed"])

    def test_13_unexpected_source_path_fails(self):
        trace = self.trace.copy()
        trace.loc[0, "source_file"] = "../outside.csv"
        self.assertFalse(self.trace_result(trace)["passed"])

    def test_14_three_source_reconciliation_passes(self):
        self.assertTrue(self.run_check(production.validate_row_counts)["passed"])

    def test_15_missing_world_bank_raw_record_fails(self):
        raw = self.read_csv(self.root / "data/interim/world_bank_profiled.csv")
        result = self.run_check(production.validate_row_counts, {"world_bank_profiled.csv": raw.iloc[1:]})
        self.assertFalse(result["passed"])
        self.assertEqual(production.validation_failures[-1]["source"].tolist(), ["World Bank"])

    def test_16_missing_wikipedia_rejection_reason_fails(self):
        rejected = self.read_csv(self.root / "data/rejected/wikipedia_rejected.csv")
        rejected.loc[0, "reject_reason"] = ""
        result = self.run_check(production.validate_row_counts, {"wikipedia_rejected.csv": rejected})
        self.assertFalse(result["passed"])

    def test_17_wrong_wikipedia_rejected_source_key_fails(self):
        rejected = self.read_csv(self.root / "data/rejected/wikipedia_rejected.csv")
        rejected.loc[0, "source_row"] = 9999
        result = self.run_check(production.validate_row_counts, {"wikipedia_rejected.csv": rejected})
        self.assertFalse(result["passed"])

    def test_18_duplicate_fao_input_provenance_fails(self):
        raw = self.read_csv(self.root / "data/interim/fao_profiled.csv")
        raw.loc[1, ["source_file", "source_row", "series_name"]] = raw.loc[0, ["source_file", "source_row", "series_name"]].to_numpy()
        self.assertFalse(self.run_check(production.validate_row_counts, {"fao_profiled.csv": raw})["passed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
