import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

from database import category_summary
from main import COLUMNS, PROJECT_DIR, clean_products, read_products, save_snapshot


def product(product_id, title, rating, reviews, category="electronics"):
    return (product_id, title, 100, "", category, "", rating, reviews)


class PipelineTests(unittest.TestCase):
    def test_invalid_rows_are_rejected(self):
        sample = read_products(PROJECT_DIR / "Data" / "products_cleaned.csv")
        for column, value in (
            ("id", sample.loc[1, "id"]),
            ("title", "  "),
            ("price", "inf"),
            ("rating_rate", "5.1"),
            ("rating_count", "2.5"),
        ):
            with self.subTest(column=column):
                raw = sample.copy()
                raw.loc[0, column] = value
                with self.assertRaises(ValueError):
                    clean_products(raw)

    def test_boolean_metrics_are_rejected(self):
        for column, value in (
            ("id", True),
            ("price", False),
            ("rating_rate", True),
            ("rating_count", False),
        ):
            with self.subTest(column=column):
                raw = pd.DataFrame([
                    product(1, "First", 4, 10),
                    product(2, "Second", 5, 3),
                ], columns=COLUMNS, dtype=object)
                raw.loc[0, column] = value
                with self.assertRaisesRegex(ValueError, column):
                    clean_products(raw)

    def test_summary_weights_ratings_and_breaks_ties(self):
        products = clean_products(pd.DataFrame([
            product(1, "Best with fewer reviews", 5, 1),
            product(2, "Best with more reviews", 5, 9),
            product(3, "Lower rating", 3, 10),
            product(4, "No reviews", 0, 0, "clothing"),
        ], columns=COLUMNS))

        with closing(sqlite3.connect(":memory:")) as connection:
            products.to_sql("products", connection, index=False)
            summary = category_summary(connection).set_index("category")

        electronics = summary.loc["electronics"]
        self.assertEqual(electronics["average_rating"], 4.33)
        self.assertEqual(electronics["review_weighted_rating"], 4)
        self.assertEqual(electronics["top_rated_product"], "Best with more reviews")
        self.assertTrue(pd.isna(summary.loc["clothing", "review_weighted_rating"]))

    def test_snapshot_contains_matching_outputs_and_can_be_rerun(self):
        products = clean_products(read_products(PROJECT_DIR / "Data" / "products_cleaned.csv"))

        with TemporaryDirectory() as temp:
            folder = Path(temp)
            first = save_snapshot(products, folder)
            second = save_snapshot(products.iloc[:1], folder)
            self.assertNotEqual(first, second)
            self.assertEqual(
                {path.name for path in first.iterdir()},
                {
                    "products_cleaned.csv", "products.db", "category_summary.csv",
                    "category_distribution.png", "top_rated_products.png",
                },
            )
            for snapshot, count in ((first, 20), (second, 1)):
                with closing(sqlite3.connect(snapshot / "products.db")) as connection:
                    stored_count = connection.execute("SELECT COUNT(*) FROM products").fetchone()[0]
                exported_products = pd.read_csv(snapshot / "products_cleaned.csv")
                summary = pd.read_csv(snapshot / "category_summary.csv")
                self.assertEqual(stored_count, count)
                self.assertEqual(len(exported_products), count)
                self.assertEqual(summary["total_products"].sum(), count)

    def test_failed_chart_does_not_publish_a_partial_run(self):
        products = clean_products(pd.DataFrame([product(1, "Sample", 4, 10)], columns=COLUMNS))
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            with patch("main.save_charts", side_effect=OSError("Cannot save chart")):
                with self.assertRaises(OSError):
                    save_snapshot(products, folder)
            self.assertEqual(list(folder.iterdir()), [])
