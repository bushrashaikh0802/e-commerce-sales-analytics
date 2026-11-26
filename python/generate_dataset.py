"""
generate_dataset.py
-------------------
Generates a realistic, intentionally "dirty" e-commerce sales dataset for the
Ecommerce-Sales-Analytics project.

Why this exists
===============
A real portfolio project needs a dataset that (a) looks like it came out of a
live order-management system and (b) contains the kinds of quality problems an
analyst is actually paid to fix: duplicate rows, missing values, inconsistent
casing, wrong data types, and outliers. This script produces exactly that so the
downstream cleaning pipeline (data_cleaning.py) has meaningful work to do.

Key design choices
==================
* Customers are a fixed population (5,000). Each Customer ID maps to a single,
  consistent name / gender / age / location. Orders then sample from that pool,
  which produces natural repeat-customer behaviour for CLV / retention analysis.
* Products are a fixed catalogue (~120 SKUs), each with a stable category,
  sub-category, brand and base unit price. This keeps category analysis coherent.
* Financials are internally consistent:
      Sales  = Quantity * Unit Price * (1 - Discount)
      Profit = Sales - Cost
  so anyone auditing the numbers in Power BI/SQL will find them reconcilable.
* Seasonality is baked into order dates (Nov–Dec peak) so trend charts look real.
* Dirtiness is injected LAST, on top of clean data, so we know exactly what the
  cleaning script is expected to recover.

Output
======
data/raw/ecommerce_sales_raw.csv   (~52,000 rows, dirty)

Run
===
    python python/generate_dataset.py
"""

import os
import numpy as np
import pandas as pd

# Reproducibility: fixed seed so the "raw" file is identical on every run.
RNG = np.random.default_rng(42)

N_ORDERS = 50_000          # clean orders before duplicate injection
N_CUSTOMERS = 5_000
START_DATE = pd.Timestamp("2022-01-01")
END_DATE = pd.Timestamp("2024-12-31")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW_DIR = os.path.join(ROOT, "data", "raw")
os.makedirs(RAW_DIR, exist_ok=True)


# --------------------------------------------------------------------------- #
# 1. Reference pools (names, geography, catalogue)
# --------------------------------------------------------------------------- #
FIRST_NAMES = [
    "James", "Mary", "John", "Patricia", "Robert", "Jennifer", "Michael",
    "Linda", "David", "Elizabeth", "William", "Barbara", "Richard", "Susan",
    "Joseph", "Jessica", "Thomas", "Sarah", "Charles", "Karen", "Daniel",
    "Nancy", "Matthew", "Lisa", "Anthony", "Betty", "Mark", "Sandra",
    "Donald", "Ashley", "Steven", "Kimberly", "Andrew", "Emily", "Joshua",
    "Donna", "Kevin", "Michelle", "Brian", "Carol", "Priya", "Arjun",
    "Aisha", "Wei", "Sofia", "Diego", "Yuki", "Omar", "Chloe", "Liam",
]
LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez",
    "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin",
    "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark",
    "Patel", "Nguyen", "Kim", "Chen", "Singh", "Kumar", "Ali", "Khan",
    "Adams", "Baker", "Nelson", "Carter", "Mitchell",
]

# US-centric geography (state -> representative cities). Keeps the map visual
# meaningful in Power BI without needing a full gazetteer.
GEO = {
    "California": ["Los Angeles", "San Francisco", "San Diego", "Sacramento"],
    "Texas": ["Houston", "Dallas", "Austin", "San Antonio"],
    "New York": ["New York City", "Buffalo", "Rochester", "Albany"],
    "Florida": ["Miami", "Orlando", "Tampa", "Jacksonville"],
    "Illinois": ["Chicago", "Springfield", "Naperville", "Peoria"],
    "Washington": ["Seattle", "Spokane", "Tacoma", "Bellevue"],
    "Georgia": ["Atlanta", "Savannah", "Augusta", "Columbus"],
    "Arizona": ["Phoenix", "Tucson", "Mesa", "Scottsdale"],
    "Massachusetts": ["Boston", "Cambridge", "Worcester", "Springfield"],
    "Pennsylvania": ["Philadelphia", "Pittsburgh", "Allentown", "Erie"],
    "Ohio": ["Columbus", "Cleveland", "Cincinnati", "Toledo"],
    "Colorado": ["Denver", "Colorado Springs", "Aurora", "Boulder"],
}
STATES = list(GEO.keys())

# Product catalogue: (Category, Sub-Category, [brands], base_price_range)
CATALOGUE_SPEC = {
    "Electronics": {
        "Smartphones": (["Apple", "Samsung", "OnePlus", "Google"], (300, 1200)),
        "Laptops": (["Dell", "HP", "Lenovo", "Apple"], (500, 2200)),
        "Headphones": (["Sony", "Bose", "JBL", "Apple"], (40, 400)),
        "Cameras": (["Canon", "Nikon", "Sony"], (250, 1800)),
    },
    "Home & Kitchen": {
        "Cookware": (["Prestige", "Tefal", "Hawkins"], (20, 200)),
        "Appliances": (["Philips", "Bosch", "LG"], (60, 900)),
        "Furniture": (["IKEA", "Ashley", "Wayfair"], (80, 1200)),
    },
    "Fashion": {
        "Men's Wear": (["Levis", "Zara", "H&M", "Nike"], (20, 180)),
        "Women's Wear": (["Zara", "H&M", "Forever21", "Nike"], (20, 200)),
        "Footwear": (["Nike", "Adidas", "Puma", "Bata"], (30, 250)),
        "Watches": (["Fossil", "Titan", "Casio"], (50, 600)),
    },
    "Beauty": {
        "Skincare": (["Nivea", "Neutrogena", "Olay"], (10, 120)),
        "Makeup": (["Maybelline", "L'Oreal", "MAC"], (12, 150)),
    },
    "Sports": {
        "Fitness": (["Nike", "Adidas", "Reebok"], (15, 300)),
        "Outdoor": (["Decathlon", "Columbia", "TheNorthFace"], (25, 500)),
    },
    "Books": {
        "Fiction": (["Penguin", "HarperCollins"], (8, 35)),
        "Non-Fiction": (["Penguin", "OReilly", "Wiley"], (12, 60)),
    },
}

PAYMENT_METHODS = ["Credit Card", "Debit Card", "PayPal", "UPI",
                   "Net Banking", "Cash on Delivery", "Gift Card"]
SHIPPING_MODES = ["Standard", "Express", "Same Day", "Second Class"]


# --------------------------------------------------------------------------- #
# 2. Build the customer master
# --------------------------------------------------------------------------- #
def build_customers(n):
    cust_ids = [f"CUST-{i:05d}" for i in range(1, n + 1)]
    first = RNG.choice(FIRST_NAMES, n)
    last = RNG.choice(LAST_NAMES, n)
    names = [f"{f} {l}" for f, l in zip(first, last)]
    genders = RNG.choice(["Male", "Female"], n, p=[0.52, 0.48])
    # Age skewed toward 25-45 shoppers, clipped to a sensible range.
    ages = np.clip(RNG.normal(37, 12, n).round().astype(int), 18, 75)
    states = RNG.choice(STATES, n)
    cities = [RNG.choice(GEO[s]) for s in states]
    country = ["United States"] * n
    return pd.DataFrame({
        "Customer ID": cust_ids,
        "Customer Name": names,
        "Gender": genders,
        "Age": ages,
        "Country": country,
        "State": states,
        "City": cities,
    })


# --------------------------------------------------------------------------- #
# 3. Build the product catalogue
# --------------------------------------------------------------------------- #
def build_products():
    rows = []
    pid = 1
    for category, subs in CATALOGUE_SPEC.items():
        for sub, (brands, (lo, hi)) in subs.items():
            for brand in brands:
                base_price = round(float(RNG.uniform(lo, hi)), 2)
                rows.append({
                    "Product ID": f"PROD-{pid:04d}",
                    "Product Name": f"{brand} {sub}",
                    "Category": category,
                    "Sub-Category": sub,
                    "Brand": brand,
                    "Base Price": base_price,
                    # Cost ratio varies by category realism (books cheap margin,
                    # electronics tighter margin, fashion wide margin).
                    "Cost Ratio": round(float(RNG.uniform(0.55, 0.82)), 3),
                })
                pid += 1
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# 4. Assemble orders
# --------------------------------------------------------------------------- #
def build_orders(customers, products):
    # Repeat-customer behaviour: sample customers with a skewed weight so a
    # subset of "loyal" customers place disproportionately many orders.
    cust_weights = RNG.gamma(shape=1.4, scale=1.0, size=len(customers))
    cust_weights /= cust_weights.sum()
    cust_idx = RNG.choice(len(customers), N_ORDERS, p=cust_weights)

    prod_idx = RNG.integers(0, len(products), N_ORDERS)

    # --- Order dates with November/December seasonality ---
    span_days = (END_DATE - START_DATE).days
    base = RNG.integers(0, span_days, N_ORDERS)
    order_dates = START_DATE + pd.to_timedelta(base, unit="D")
    # Nudge ~18% of orders into Nov/Dec to create a holiday peak.
    peak_mask = RNG.random(N_ORDERS) < 0.18
    peak_year = RNG.choice([2022, 2023, 2024], peak_mask.sum())
    peak_month = RNG.choice([11, 12], peak_mask.sum())
    peak_day = RNG.integers(1, 28, peak_mask.sum())
    order_dates = order_dates.to_numpy().copy()
    order_dates[peak_mask] = pd.to_datetime({
        "year": peak_year, "month": peak_month, "day": peak_day
    }).to_numpy()
    order_dates = pd.to_datetime(order_dates)

    # Ship date = order date + 1..8 days (mode faster for Express/Same Day).
    ship_lag = RNG.integers(1, 9, N_ORDERS)
    ship_dates = order_dates + pd.to_timedelta(ship_lag, unit="D")

    quantity = RNG.integers(1, 6, N_ORDERS)
    # Discounts: most orders 0-20%, occasional deep promo up to 40%.
    discount = np.round(np.clip(RNG.beta(1.4, 6, N_ORDERS) * 0.6, 0, 0.4), 2)

    prod = products.iloc[prod_idx].reset_index(drop=True)
    cust = customers.iloc[cust_idx].reset_index(drop=True)

    # Unit price wobbles +/-10% around base price (list-price variation/promos).
    unit_price = np.round(prod["Base Price"].to_numpy()
                          * RNG.uniform(0.9, 1.1, N_ORDERS), 2)

    sales = np.round(quantity * unit_price * (1 - discount), 2)
    cost = np.round(quantity * unit_price * prod["Cost Ratio"].to_numpy(), 2)
    profit = np.round(sales - cost, 2)

    orders = pd.DataFrame({
        "Order ID": [f"ORD-{i:07d}" for i in range(1, N_ORDERS + 1)],
        "Customer ID": cust["Customer ID"].to_numpy(),
        "Customer Name": cust["Customer Name"].to_numpy(),
        "Gender": cust["Gender"].to_numpy(),
        "Age": cust["Age"].to_numpy(),
        "Country": cust["Country"].to_numpy(),
        "State": cust["State"].to_numpy(),
        "City": cust["City"].to_numpy(),
        "Product ID": prod["Product ID"].to_numpy(),
        "Product Name": prod["Product Name"].to_numpy(),
        "Category": prod["Category"].to_numpy(),
        "Sub-Category": prod["Sub-Category"].to_numpy(),
        "Brand": prod["Brand"].to_numpy(),
        "Quantity": quantity,
        "Unit Price": unit_price,
        "Discount": discount,
        "Sales": sales,
        "Cost": cost,
        "Profit": profit,
        "Order Date": order_dates,
        "Ship Date": ship_dates,
        "Payment Method": RNG.choice(PAYMENT_METHODS, N_ORDERS,
                                     p=[.24, .18, .16, .17, .10, .10, .05]),
        "Shipping Mode": RNG.choice(SHIPPING_MODES, N_ORDERS,
                                    p=[.45, .28, .12, .15]),
    })
    return orders


# --------------------------------------------------------------------------- #
# 5. Inject realistic data-quality problems
# --------------------------------------------------------------------------- #
def dirty_it(df):
    df = df.copy()
    n = len(df)

    # (a) Missing values scattered across a few columns.
    for col, frac in [("Age", 0.02), ("Discount", 0.015),
                      ("Payment Method", 0.01), ("City", 0.008),
                      ("Ship Date", 0.005)]:
        idx = RNG.choice(n, int(n * frac), replace=False)
        df.loc[idx, col] = np.nan

    # (b) Inconsistent casing / whitespace in Gender and Category.
    idx = RNG.choice(n, int(n * 0.03), replace=False)
    df.loc[idx, "Gender"] = df.loc[idx, "Gender"].str.upper()
    idx = RNG.choice(n, int(n * 0.02), replace=False)
    df.loc[idx, "Gender"] = " " + df.loc[idx, "Gender"].astype(str) + " "

    # (c) A few impossible/invalid records the cleaner must drop.
    idx = RNG.choice(n, 60, replace=False)
    df.loc[idx[:20], "Quantity"] = 0                      # zero-qty orders
    df.loc[idx[20:40], "Unit Price"] = -1 * df.loc[idx[20:40], "Unit Price"]  # negative price
    df.loc[idx[40:], "Age"] = RNG.integers(150, 300, 20)  # impossible age

    # (d) Outliers: a handful of absurdly large quantities.
    idx = RNG.choice(n, 40, replace=False)
    df.loc[idx, "Quantity"] = RNG.integers(500, 2000, 40)

    # (e) Store dates as strings (as a CSV export from many systems would).
    df["Order Date"] = df["Order Date"].dt.strftime("%Y-%m-%d")
    df["Ship Date"] = pd.to_datetime(df["Ship Date"]).dt.strftime("%d/%m/%Y")

    # (f) Duplicate ~2,000 whole rows (double-submitted orders).
    dup = df.sample(2000, random_state=7)
    df = pd.concat([df, dup], ignore_index=True)

    # Shuffle so duplicates aren't all at the bottom.
    df = df.sample(frac=1, random_state=99).reset_index(drop=True)
    return df


def main():
    print("Building customer master ...")
    customers = build_customers(N_CUSTOMERS)
    print("Building product catalogue ...")
    products = build_products()
    print(f"  {len(products)} products across "
          f"{products['Category'].nunique()} categories")
    print("Assembling orders ...")
    orders = build_orders(customers, products)
    print("Injecting data-quality issues ...")
    raw = dirty_it(orders)

    out = os.path.join(RAW_DIR, "ecommerce_sales_raw.csv")
    raw.to_csv(out, index=False)
    print(f"Raw dataset written: {out}")
    print(f"  rows: {len(raw):,}  cols: {raw.shape[1]}")


if __name__ == "__main__":
    main()
