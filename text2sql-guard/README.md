# Olist E-Commerce SQL Practice

I made this project to practice SQL using the Olist Brazilian E-commerce dataset from Kaggle.
Its a dataset from 2016-2018 with around 99k orders.

## What I did

I wrote 12 SQL queries ranging from easy to hard.
All queries are tested and working. Results are in [results.md](results.md).

## Tables used

| Table | Rows |
|---|---|
| orders | ~99,441 |
| customers | ~99,441 |
| order_items | ~112,650 |
| order_payments | ~103,886 |
| order_reviews | ~99,224 |
| sellers | ~30,952 |
| products | ~32,951 |
| product_category_name_translation | ~71 |

## How to run

1. Download the csv files from [here](https://www.kaggle.com/datasets/brunoleoni/olist-brazilian-ecommerce)
2. Load them into MySQL / PostgreSQL / DuckDB
3. Run the queries below

If you are using DuckDB (no setup needed):

```bash
pip install duckdb   