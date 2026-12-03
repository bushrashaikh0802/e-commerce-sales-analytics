"""
build_dashboard.py
------------------
Publishes the interactive dashboard (dashboard/_template.html) as
dashboard/dashboard.html.

How it works
============
The dashboard no longer has any data baked into the page. Users import their
own orders with the "Import CSV" button (or drag & drop a file). The browser
parses the file, auto-detects the columns (Order Date, Sales, Profit,
Category, State ...), and builds every KPI, chart, insight and the data table
from it. Nothing is uploaded to a server.

The cleaned dataset produced by data_cleaning.py
(data/cleaned/ecommerce_sales_clean.csv) is still available from the
dashboard's "Try sample dataset" button, which loads it on demand when the
site is served over HTTP (GitHub Pages, Vercel, or `python -m http.server`).

Run
===
    python python/build_dashboard.py
"""

import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEMPLATE = os.path.join(ROOT, "dashboard", "_template.html")
OUT = os.path.join(ROOT, "dashboard", "dashboard.html")


def main():
    shutil.copyfile(TEMPLATE, OUT)
    size_kb = os.path.getsize(OUT) / 1e3
    print(f"Dashboard written: {OUT}")
    print(f"  embedded data : none (import a CSV in the browser)")
    print(f"  file size     : {size_kb:.0f} KB")


if __name__ == "__main__":
    main()
