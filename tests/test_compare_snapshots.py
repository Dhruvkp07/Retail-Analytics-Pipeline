import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from compare_snapshots import compare_snapshots
from main import COLUMNS, PROJECT_DIR


class SnapshotComparisonTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.old = Path(directory.name) / "old.csv"
        self.new = Path(directory.name) / "new.csv"

    def write_snapshot(self, path, products):
        rows = [",".join(COLUMNS)]
        rows.extend(
            f"{product_id},Product {product_id},{price},,electronics,,4,10"
            for product_id, price in products
        )
        path.write_text("\n".join(rows) + "\n", encoding="utf-8")

    def test_unchanged_prices_and_ids(self):
        self.write_snapshot(self.old, [(2, "3.00"), (1, "5")])
        self.write_snapshot(self.new, [(1, "5.0"), (2, "3")])
        self.assertEqual(
            compare_snapshots(self.old, self.new),
            {"added_ids": [], "removed_ids": [], "changed_prices": []},
        )

    def test_added_removed_and_changed_products_are_sorted(self):
        self.write_snapshot(self.old, [(9, 10), (6, 12), (5, 2), (3, 4), (1, 8)])
        self.write_snapshot(self.new, [(8, 19), (5, 3), (3, 6), (1, 8), (2, 14)])
        self.assertEqual(
            compare_snapshots(self.old, self.new),
            {
                "added_ids": [2, 8],
                "removed_ids": [6, 9],
                "changed_prices": [
                    {"id": 3, "old_price": 4.0, "new_price": 6.0},
                    {"id": 5, "old_price": 2.0, "new_price": 3.0},
                ],
            },
        )

    def test_invalid_snapshots_identify_the_file_and_problem(self):
        self.write_snapshot(self.old, [(1, 10)])
        for products, message in (
            ([(1, "invalid")], "price must be"),
            ([(1, 10), (1, 20)], "Product IDs must be unique"),
            ([], "product dataset is empty"),
        ):
            with self.subTest(message=message):
                self.write_snapshot(self.new, products)
                with self.assertRaises(ValueError) as failure:
                    compare_snapshots(self.old, self.new)
                self.assertIn(str(self.new), str(failure.exception))
                self.assertIn(message, str(failure.exception))

    def test_rows_wider_than_the_header_are_rejected(self):
        self.write_snapshot(self.old, [(1, 10)])
        self.write_snapshot(self.new, [(1, 20)])
        header, row = self.new.read_text(encoding="utf-8").splitlines()
        self.new.write_text(f"{header}\nextra,{row}\n", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "CSV rows must match the header"):
            compare_snapshots(self.old, self.new)

    def test_missing_snapshot_exits_cleanly(self):
        self.write_snapshot(self.old, [(1, 10)])
        result = subprocess.run(
            [sys.executable, str(PROJECT_DIR / "compare_snapshots.py"),
             str(self.old), str(self.new)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("Snapshot comparison failed:", result.stderr)
        self.assertIn(str(self.new), result.stderr)
        self.assertNotIn("Traceback", result.stderr)
