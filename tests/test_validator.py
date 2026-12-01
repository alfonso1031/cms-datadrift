import csv
import tempfile
import unittest
from pathlib import Path

from cms_datadrift.validator import inspect_csv


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "sample.csv"

    def write_csv(self, rows, columns=("Run", "Event", "M", "pt1", "pt2")):
        with self.path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(columns)
            writer.writerows(rows)

    def test_clean_file_reports_rows_and_no_issues(self):
        self.write_csv([[1, 2, 10.2, 3, 4], [1, 3, 5, 6, 7]])
        result = inspect_csv(self.path)
        self.assertEqual(result["row_count"], 2)
        self.assertEqual(result["duplicate_run_event_rows"], 0)
        self.assertEqual(result["columns"]["M"]["missing"], 0)
        self.assertEqual(result["columns"]["M"]["negative"], 0)
        self.assertEqual(len(result["sha256"]), 64)

    def test_counts_missing_invalid_nonfinite_negative_and_duplicates(self):
        self.write_csv([[1, 2, "", -3, 1], [1, 2, "inf", "bad", 1], [1, 3, -1, 2, 3]])
        result = inspect_csv(self.path)
        self.assertEqual(result["duplicate_run_event_rows"], 1)
        self.assertEqual(result["columns"]["M"]["missing"], 1)
        self.assertEqual(result["columns"]["M"]["nonfinite"], 1)
        self.assertEqual(result["columns"]["M"]["negative"], 1)
        self.assertEqual(result["columns"]["pt1"]["invalid_numeric"], 1)
        self.assertEqual(result["columns"]["pt1"]["negative"], 1)

    def test_identifier_types_are_reported(self):
        self.write_csv([["run-x", 2, 10.2, 3, 4], [1, "inf", 5, 6, 7]])
        result = inspect_csv(self.path)
        self.assertEqual(result["identifier_columns"]["Run"]["invalid_numeric"], 1)
        self.assertEqual(result["identifier_columns"]["Event"]["nonfinite"], 1)

    def test_missing_file_empty_file_and_missing_columns_are_errors(self):
        with self.assertRaises(ValueError): inspect_csv(self.path)
        self.path.write_text("", encoding="utf-8")
        with self.assertRaises(ValueError): inspect_csv(self.path)
        self.write_csv([[1]], columns=("Run",))
        with self.assertRaises(ValueError): inspect_csv(self.path)


if __name__ == "__main__":
    unittest.main()
