import argparse
import json
from pathlib import Path

from pandas import RangeIndex

from main import clean_products, read_products


def read_prices(path):
    try:
        raw = read_products(path)
        if not isinstance(raw.index, RangeIndex):
            raise ValueError("CSV rows must match the header.")
        return clean_products(raw).set_index("id")["price"].to_dict()
    except (OSError, ValueError) as error:
        raise ValueError(f"{path}: {error}") from error


def compare_snapshots(old_path, new_path):
    old_prices = read_prices(old_path)
    new_prices = read_prices(new_path)
    old_ids = old_prices.keys()
    new_ids = new_prices.keys()

    return {
        "added_ids": sorted(new_ids - old_ids),
        "removed_ids": sorted(old_ids - new_ids),
        "changed_prices": [
            {"id": product_id, "old_price": old_prices[product_id],
             "new_price": new_prices[product_id]}
            for product_id in sorted(old_ids & new_ids)
            if old_prices[product_id] != new_prices[product_id]
        ],
    }


def main():
    parser = argparse.ArgumentParser(description="Compare prices and IDs in two product snapshots.")
    parser.add_argument("old_csv", type=Path, help="Earlier products_cleaned.csv")
    parser.add_argument("new_csv", type=Path, help="Later products_cleaned.csv")
    args = parser.parse_args()

    try:
        report = compare_snapshots(args.old_csv, args.new_csv)
    except ValueError as error:
        parser.exit(1, f"Snapshot comparison failed: {error}\n")

    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
