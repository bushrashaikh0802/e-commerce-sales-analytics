"""
load_to_sql.py
--------------
Loads the cleaned dataset into the star schema in ``sql/schema.sql`` and runs
every business query in ``sql/analysis_queries.sql``.

SQLite is used by default so it works anywhere with no database server
(``data/ecommerce.db``). The schema and queries are portable to MySQL 8+.

Run
===
    python python/load_to_sql.py                 # load + run all queries
    python python/load_to_sql.py --export        # also save results to reports/sql/*.csv
    python python/load_to_sql.py --query kpi_by_year
"""

from __future__ import annotations

import argparse
import os
import re
import sqlite3

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CLEAN = os.path.join(ROOT, "data", "cleaned", "ecommerce_sales_clean.csv")
DB = os.path.join(ROOT, "data", "ecommerce.db")
SCHEMA = os.path.join(ROOT, "sql", "schema.sql")
QUERIES = os.path.join(ROOT, "sql", "analysis_queries.sql")


def build_tables(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Split the flat cleaned file into dimension and fact tables."""
    first = lambda g: g.mode().iat[0] if not g.mode().empty else g.iat[0]  # noqa: E731
    customers = (df.groupby("Customer ID")
                 .agg(customer_name=("Customer Name", first), gender=("Gender", first),
                      age=("Age", first), age_group=("Customer Age Group", first),
                      city=("City", first), state=("State", first), country=("Country", first))
                 .reset_index().rename(columns={"Customer ID": "customer_id"}))
    products = (df.groupby("Product ID")
                .agg(product_name=("Product Name", first), category=("Category", first),
                     sub_category=("Sub-Category", first), brand=("Brand", first))
                .reset_index().rename(columns={"Product ID": "product_id"}))
    dates = pd.to_datetime(pd.concat([df["Order Date"], df["Ship Date"]]).drop_duplicates())
    dim_date = pd.DataFrame({
        "date_key": dates.dt.strftime("%Y%m%d").astype(int),
        "full_date": dates.dt.strftime("%Y-%m-%d"),
        "year": dates.dt.year, "quarter": "Q" + dates.dt.quarter.astype(str),
        "month": dates.dt.month, "month_name": dates.dt.month_name(), "weekday": dates.dt.day_name(),
    }).sort_values("date_key")
    fact = pd.DataFrame({
        "line_id": range(1, len(df) + 1),
        "order_id": df["Order ID"], "customer_id": df["Customer ID"], "product_id": df["Product ID"],
        "order_date_key": pd.to_datetime(df["Order Date"]).dt.strftime("%Y%m%d").astype(int),
        "ship_date_key": pd.to_datetime(df["Ship Date"]).dt.strftime("%Y%m%d").astype(int),
        "quantity": df["Quantity"], "unit_price": df["Unit Price"], "discount": df["Discount"],
        "sales": df["Sales"], "cost": df["Cost"], "profit": df["Profit"],
        "payment_method": df["Payment Method"], "shipping_mode": df["Shipping Mode"],
        "delivery_days": df["Delivery Days"],
    })
    return {"dim_customer": customers, "dim_product": products, "dim_date": dim_date, "fact_sales": fact}


def parse_queries(path: str) -> dict[str, str]:
    text = open(path, encoding="utf-8").read()
    parts = re.split(r"^-- name:\s*(\w+)\s*$", text, flags=re.M)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def load(db_path: str = DB, csv_path: str = CLEAN) -> sqlite3.Connection:
    con = sqlite3.connect(db_path)
    con.executescript(open(SCHEMA, encoding="utf-8").read())
    for name, table in build_tables(pd.read_csv(csv_path)).items():
        table.to_sql(name, con, if_exists="append", index=False)
        print(f"  loaded {name:<13} {len(table):>7,} rows")
    con.commit()
    return con


def main():
    ap = argparse.ArgumentParser(description="Load the star schema and run the SQL analysis.")
    ap.add_argument("--db", default=DB)
    ap.add_argument("--query", help="run only this query name")
    ap.add_argument("--export", action="store_true", help="save each result to reports/sql/<name>.csv")
    a = ap.parse_args()
    print(f"Building {os.path.relpath(a.db, ROOT)} from the cleaned data…")
    con = load(a.db)
    out_dir = os.path.join(ROOT, "reports", "sql")
    if a.export:
        os.makedirs(out_dir, exist_ok=True)
    for name, sql in parse_queries(QUERIES).items():
        if a.query and name != a.query:
            continue
        res = pd.read_sql_query(sql, con)
        print(f"\n== {name} ({len(res)} rows)")
        print(res.head(12).to_string(index=False))
        if a.export:
            res.to_csv(os.path.join(out_dir, f"{name}.csv"), index=False)
    con.close()


if __name__ == "__main__":
    main()
