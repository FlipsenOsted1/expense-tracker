import argparse
import contextlib
import csv
import io
import tempfile
import unittest
from pathlib import Path

import expense_tracker as et


class ParsingTests(unittest.TestCase):
    def test_amount_is_exact(self):
        self.assertEqual(et.parse_amount("19.99"), 1999)
        self.assertEqual(et.parse_amount("5"), 500)

    def test_bad_amounts_are_rejected(self):
        for text in ("0", "-1", "1.234", "abc", "NaN", "Infinity"):
            with self.subTest(text), self.assertRaises(argparse.ArgumentTypeError):
                et.parse_amount(text)

    def test_bad_date_is_rejected(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            et.parse_date("2026-02-30")


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.db = et.connect(":memory:")
        self.addCleanup(self.db.close)
        et.add_expense(self.db, 1250, "food", "2026-12-01", "lunch")
        et.add_expense(self.db, 750, "food", "2026-12-02")
        et.add_expense(self.db, 3000, "transport", "2026-12-03")
        et.add_expense(self.db, 9900, "food", "2026-11-30")

    def test_summary_covers_only_the_month(self):
        self.assertEqual(
            et.summarize(self.db, "2026-12"), [("transport", 3000), ("food", 2000)]
        )

    def test_list_filters_by_month(self):
        self.assertEqual(len(et.list_expenses(self.db)), 4)
        self.assertEqual(len(et.list_expenses(self.db, "2026-11")), 1)

    def test_delete(self):
        self.assertTrue(et.delete_expense(self.db, 1))
        self.assertFalse(et.delete_expense(self.db, 1))

    def test_export(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "out.csv"
            self.assertEqual(et.export_csv(self.db, path, "2026-12"), 3)
            with open(path, newline="", encoding="utf-8") as handle:
                rows = list(csv.reader(handle))
        self.assertEqual(rows[1], ["1", "2026-12-01", "12.50", "food", "lunch"])


class CommandLineTests(unittest.TestCase):
    def test_add_persists_between_runs(self):
        with tempfile.TemporaryDirectory() as folder:
            db = str(Path(folder) / "test.db")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                et.main(["--db", db, "add", "4.50", "Coffee", "--date", "2026-12-01"])
                et.main(["--db", db, "summary", "--month", "2026-12"])
        self.assertIn("coffee", output.getvalue())
        self.assertIn("4.50", output.getvalue())


if __name__ == "__main__":
    unittest.main()
