import argparse
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import shorten
from urllib.request import Request, urlopen

import pandas as pd
from matplotlib.figure import Figure
from pandas.api.types import is_bool

from database import category_summary


PROJECT_DIR = Path(__file__).resolve().parent
PRODUCTS_URL = "https://fakestoreapi.com/products"
COLUMNS = [
    "id", "title", "price", "description", "category", "image",
    "rating_rate", "rating_count",
]


def read_products(csv_path):
    if csv_path is not None:
        return pd.read_csv(csv_path, dtype=str, keep_default_na=False)

    request = Request(
        PRODUCTS_URL,
        headers={"Accept": "application/json", "User-Agent": "RetailAnalyticsPipeline/1.0"},
    )
    with urlopen(request, timeout=15) as response:
        products = json.load(response)

    if not isinstance(products, list) or not all(
        isinstance(product, dict) for product in products
    ):
        raise ValueError("Expected a list of products from FakeStore API.")

    return pd.json_normalize(products, sep="_")


def clean_products(raw):
    if raw.empty:
        raise ValueError("The product dataset is empty.")

    missing = sorted(set(COLUMNS) - set(raw.columns))
    if missing:
        raise ValueError(f"Missing product columns: {', '.join(missing)}")

    products = raw[COLUMNS].copy()
    for column in ("title", "category"):
        values = products[column].map(
            lambda value: value.strip() if isinstance(value, str) else ""
        )
        if values.eq("").any():
            raise ValueError(f"{column} must be non-empty text.")
        products[column] = values

    for column in ("id", "price", "rating_rate", "rating_count"):
        if products[column].map(is_bool).any():
            raise ValueError(f"{column} must be numeric and cannot be a boolean.")

    for column, minimum in (("id", 1), ("rating_count", 0)):
        values = pd.to_numeric(products[column], errors="coerce")
        in_range = values.ge(minimum) & values.lt(2**63)
        if not in_range.all() or not values.mod(1).eq(0).all():
            raise ValueError(f"{column} must be a valid whole number of at least {minimum}.")
        products[column] = values.astype("int64")

    price = pd.to_numeric(products["price"], errors="coerce")
    if not (price.ge(0) & price.lt(float("inf"))).all():
        raise ValueError("price must be a finite, non-negative number.")
    products["price"] = price.astype(float)

    ratings = pd.to_numeric(products["rating_rate"], errors="coerce")
    if not ratings.between(0, 5).all():
        raise ValueError("rating_rate must be between 0 and 5.")
    products["rating_rate"] = ratings.astype(float)

    if products["id"].duplicated().any():
        raise ValueError("Product IDs must be unique.")

    return products.sort_values("id")


def save_charts(products, summary, folder):
    figure = Figure(figsize=(8, 4))
    axes = figure.subplots()
    axes.barh(summary["category"], summary["total_products"], color="#376e94")
    axes.invert_yaxis()
    axes.set(title="Products by category", xlabel="Products")
    axes.xaxis.get_major_locator().set_params(integer=True)
    figure.tight_layout()
    figure.savefig(folder / "category_distribution.png")

    top = products.sort_values(
        ["rating_rate", "rating_count", "id"], ascending=[False, False, True]
    ).head(5)
    labels = [shorten(title, width=42, placeholder="…") for title in top["title"]]
    figure = Figure(figsize=(9, 4))
    axes = figure.subplots()
    axes.barh(range(len(top)), top["rating_rate"], color="#36796c")
    axes.set_yticks(range(len(top)), labels=labels)
    axes.invert_yaxis()
    axes.set(title="Top five products by rating", xlabel="Rating", xlim=(0, 5))
    figure.tight_layout()
    figure.savefig(folder / "top_rated_products.png")


def save_snapshot(products, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    # Make the whole run visible only after the database, CSVs and charts are ready.
    with TemporaryDirectory(prefix=f".run-{timestamp}-", dir=output_dir) as temp:
        folder = Path(temp)
        products.to_csv(folder / "products_cleaned.csv", index=False)

        with closing(sqlite3.connect(folder / "products.db")) as connection:
            products.to_sql("products", connection, index=False)
            connection.execute("CREATE UNIQUE INDEX products_id ON products(id)")
            connection.commit()
            summary = category_summary(connection)

        summary.to_csv(folder / "category_summary.csv", index=False)
        save_charts(products, summary, folder)

        snapshot = output_dir / folder.name.removeprefix(".")
        folder.rename(snapshot)

    return snapshot


def main():
    parser = argparse.ArgumentParser(description="Build a retail catalog snapshot.")
    parser.add_argument("--from-csv", type=Path, help="Use a cleaned CSV instead of the API.")
    parser.add_argument(
        "--output-dir", type=Path, default=PROJECT_DIR / "output",
        help="Parent folder for snapshots (default: output/ in the project).",
    )
    args = parser.parse_args()

    try:
        products = clean_products(read_products(args.from_csv))
        snapshot = save_snapshot(products, args.output_dir)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Pipeline failed: {error}\n")

    print(f"Saved {len(products)} products to {snapshot}")


if __name__ == "__main__":
    main()
