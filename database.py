import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

queries = {

    "Products by Category": """
    SELECT
        category,
        COUNT(*) as total_products
    FROM products
    GROUP BY category
    ORDER BY total_products DESC
    """,

    "Average Price by Category": """
    SELECT
        category,
        ROUND(AVG(price), 2) as average_price
    FROM products
    GROUP BY category
    ORDER BY average_price DESC
    """,

    "Total Reviews by Category": """
    SELECT
        category,
        SUM(rating_count) as total_reviews
    FROM products
    GROUP BY category
    ORDER BY total_reviews DESC
    """,

    "Top 5 Highest Rated Products": """
    SELECT
        title,
        rating_rate
    FROM products
    ORDER BY rating_rate DESC, rating_count DESC, id
    LIMIT 5
    """,

    "Top 5 Most Reviewed Products": """
    SELECT
        title,
        rating_count
    FROM products
    ORDER BY rating_count DESC
    LIMIT 5
    """,

    "Most Expensive Products": """
    SELECT
        title,
        price
    FROM products
    ORDER BY price DESC
    LIMIT 5
    """,

    "Category Rating Performance": """
    SELECT
        category,
        ROUND(AVG(rating_rate),2) as avg_rating
    FROM products
    GROUP BY category
    ORDER BY avg_rating DESC
    """
}

CATEGORY_SUMMARY_SQL = """
WITH ranked_products AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY category
               ORDER BY rating_rate DESC, rating_count DESC, id
           ) AS rating_rank
    FROM products
)
SELECT category,
       COUNT(*) AS total_products,
       ROUND(AVG(price), 2) AS average_price,
       SUM(rating_count) AS total_reviews,
       ROUND(AVG(rating_rate), 2) AS average_rating,
       ROUND(SUM(rating_rate * rating_count) / NULLIF(SUM(rating_count), 0), 2)
           AS review_weighted_rating,
       MAX(CASE WHEN rating_rank = 1 THEN title END) AS top_rated_product
FROM ranked_products
GROUP BY category
ORDER BY total_products DESC, category
"""


def category_summary(connection):
    return pd.read_sql_query(CATEGORY_SUMMARY_SQL, connection)


def main():
    sample_db = Path(__file__).resolve().parent / "DataBase" / "products.db"
    parser = argparse.ArgumentParser(description="Query a retail SQLite snapshot.")
    parser.add_argument("database", nargs="?", type=Path, default=sample_db)
    args = parser.parse_args()

    try:
        uri = args.database.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            for title, query in queries.items():
                print(f"\n{title}")
                print(pd.read_sql_query(query, connection).to_string(index=False))

            print("\nCategory Summary")
            print(category_summary(connection).to_string(index=False))
    except (sqlite3.Error, pd.errors.DatabaseError) as error:
        parser.exit(1, f"Could not query {args.database}: {error}\n")


if __name__ == "__main__":
    main()
