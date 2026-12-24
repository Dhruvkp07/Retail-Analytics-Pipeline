# Retail Analytics Pipeline

This project follows a product catalog from an API response to a SQL report and a Power BI dashboard. The input is FakeStore's sample catalog, which has product prices, categories and review counts.

```mermaid
flowchart LR
    A[API or sample CSV] --> B[Clean and validate]
    B --> C[SQLite]
    C --> D[Category report]
    B --> E[Product CSV]
    D --> F[PNG charts]
    B --> F
```

## Run it locally

Use Python 3.10 or newer. Install the dependencies and run the pipeline on the included sample.

```bash
python -m pip install -r requirements.txt
python main.py --from-csv Data/products_cleaned.csv
```

Run `python main.py` to fetch the current FakeStore catalog. The script checks for missing columns, duplicate IDs, invalid prices and ratings outside the 0–5 range before publishing a run.

Each run prints the path to its folder under `output/`. Pass `--output-dir path/to/folder` to choose a different parent folder. Each folder contains the cleaned product CSV, the SQLite database, a category summary CSV and two charts. Keeping one folder per run makes it possible to compare refreshes and keeps the bundled demo files in place.

Run `python database.py` to query the bundled SQLite database. To query a fresh run, pass the path to its database, for example `python database.py output/<run-folder>/products.db` with the folder name printed by the pipeline. The same SQL query also generates `category_summary.csv`.

## Compare product snapshots

Pass the earlier snapshot CSV first and the later one second.

```bash
python compare_snapshots.py output/run-older/products_cleaned.csv output/run-newer/products_cleaned.csv
```

Replace `run-older` and `run-newer` with the actual run folder names. The command prints JSON with added IDs, removed IDs and old and new prices for products whose price changed. Each list is ordered by product ID.

## What the report shows

| Category | Products | Average price | Reviews | Average rating | Review-weighted rating |
| --- | ---: | ---: | ---: | ---: | ---: |
| Electronics | 6 | 332.50 | 1,782 | 3.48 | 3.66 |
| Women's clothing | 6 | 26.29 | 1,675 | 3.68 | 3.56 |
| Jewelery | 4 | 221.00 | 970 | 3.35 | 3.61 |
| Men's clothing | 4 | 51.06 | 1,309 | 3.70 | 3.65 |

These figures come from the 20 products in the bundled sample. Electronics averaged **3.48** when every product counted equally and **3.66** when products with more reviews counted more. The weighted value uses each product's published rating multiplied by its review count, divided by the total reviews. It is blank for a category with zero reviews.

The SQL report also picks the highest-rated product in each category using `ROW_NUMBER()`. If two products share a rating, the one with more reviews ranks first. Product ID breaks any remaining tie.

## Power BI dashboard

Open [Retail_Analytics_Dashboard.pbix](Retail_Analytics_Dashboard.pbix) in Power BI Desktop to explore the bundled catalog. Use the category dropdown to filter the four KPI cards and compare product count, average price, average rating and review volume by category.

To refresh the report from a pipeline run, update the CSV source in Power Query to that run's `products_cleaned.csv`, then choose **Close & Apply**.

![Design preview of the Power BI catalog overview with four KPIs, a category filter and four bar charts](Dashboard.png/retail-catalog-preview.png)

*Design preview rendered from the sample catalog.*

The catalog provides prices and reviews. Sales and revenue analysis would require order data.

## Tests

```bash
python -m unittest discover -s tests
```

**Author** · Dhruv
