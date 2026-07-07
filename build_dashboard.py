"""
build_dashboard.py
------------------
Turns the cleaned dataset into a self-contained, interactive HTML dashboard.

How it works
============
Loading 50k raw rows into a browser as CSV would be slow and heavy. Instead we
encode the fact table *columnar* with integer-coded dimensions (category, state,
etc. become small integers that index into lookup arrays). The browser then does
real cross-filtering over these typed arrays in a few milliseconds, so every KPI
and chart recomputes live when a slicer changes — exactly like Power BI.

The columnar payload is injected into dashboard/_template.html (replacing the
/*DATA_PLACEHOLDER*/ marker) to produce dashboard/dashboard.html — one file you
can open in any browser, screenshot, or publish to GitHub Pages.

Run
===
    python python/build_dashboard.py
"""

import os
import json
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CLEAN = os.path.join(ROOT, "data", "cleaned", "ecommerce_sales_clean.csv")
TEMPLATE = os.path.join(ROOT, "dashboard", "_template.html")
OUT = os.path.join(ROOT, "dashboard", "dashboard.html")


def codes(series):
    """Return (integer codes, ordered category labels) for a text column."""
    cat = series.astype("category")
    return cat.cat.codes.astype(int).tolist(), list(cat.cat.categories)


def main():
    df = pd.read_csv(CLEAN)

    # Deterministic ordering for the customer/product lookups so the encoded
    # indices are stable.
    df["Order Date"] = pd.to_datetime(df["Order Date"])

    cat_c, cats = codes(df["Category"])
    sub_c, subs = codes(df["Sub-Category"])
    gen_c, gens = codes(df["Gender"])
    st_c, states = codes(df["State"])
    city_c, cities = codes(df["City"])
    pay_c, pays = codes(df["Payment Method"])
    ship_c, ships = codes(df["Shipping Mode"])
    age_c, ages = codes(df["Customer Age Group"].astype(str))
    cust_c, cust_ids = codes(df["Customer ID"])
    prod_c, prod_names = codes(df["Product Name"])

    payload = {
        # lookup tables
        "cats": cats, "subs": subs, "genders": gens, "states": states,
        "cities": cities, "pays": pays, "ships": ships, "ages": ages,
        "custIds": cust_ids, "prodNames": prod_names,
        # dimension code arrays (one int per row)
        "cat": cat_c, "sub": sub_c, "gender": gen_c, "state": st_c,
        "city": city_c, "pay": pay_c, "ship": ship_c, "age": age_c,
        "cust": cust_c, "prod": prod_c,
        # time
        "year": df["Year"].astype(int).tolist(),
        "month": df["Month"].astype(int).tolist(),
        # measures (rounded to whole dollars / ints to keep the file small)
        "sales": df["Sales"].round().astype(int).tolist(),
        "profit": df["Profit"].round().astype(int).tolist(),
        "qty": df["Quantity"].astype(int).tolist(),
        "disc": (df["Discount"] * 100).round().astype(int).tolist(),
        "n": int(len(df)),
        "dateMin": df["Order Date"].min().strftime("%b %Y"),
        "dateMax": df["Order Date"].max().strftime("%b %Y"),
    }

    data_js = "const DATA = " + json.dumps(payload, separators=(",", ":")) + ";"

    with open(TEMPLATE, "r", encoding="utf-8") as f:
        html = f.read()
    html = html.replace("/*DATA_PLACEHOLDER*/", data_js)

    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html)

    size_mb = os.path.getsize(OUT) / 1e6
    print(f"Dashboard written: {OUT}")
    print(f"  embedded rows : {payload['n']:,}")
    print(f"  file size     : {size_mb:.1f} MB")


if __name__ == "__main__":
    main()
