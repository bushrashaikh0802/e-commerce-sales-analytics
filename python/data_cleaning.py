"""
data_cleaning.py
----------------
Step 1 of the Ecommerce-Sales-Analytics pipeline.

Takes the raw, dirty export (data/raw/ecommerce_sales_raw.csv) and produces a
clean, analysis-ready dataset (data/cleaned/ecommerce_sales_clean.csv) plus an
Excel copy for the Power BI / business-user workflow.

The script is deliberately verbose with print statements so that when it runs it
produces a readable "data-quality report" in the terminal — the kind of audit
trail an analyst would paste into a ticket or notebook to show their work.

Cleaning steps (in order)
=========================
1.  Load raw data and take a baseline snapshot.
2.  Strip whitespace and standardise text casing (Gender, Category, etc.).
3.  Remove exact duplicate rows.
4.  Fix data types (numerics coerced, dates parsed from mixed formats).
5.  Convert Order Date / Ship Date to real datetimes.
6.  Remove invalid records (non-positive qty/price, impossible ages,
    ship-before-order).
7.  Handle missing values (median / mode / rule-based imputation, drop where
    imputation would be dishonest).
8.  Detect and handle outliers (Quantity capped at Tukey's extreme fence,
    Q3 + 3 x IQR).
9.  Recompute financials so Sales / Cost / Profit stay internally consistent.
10. Engineer calculated columns (Profit Margin, Month, Year, Quarter, Weekday,
    Customer Age Group, Delivery Days, Order Value bucket).
11. Final validation + write outputs.

Run
===
    python python/data_cleaning.py
"""

import os
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, "data", "raw", "ecommerce_sales_raw.csv")
CLEAN_DIR = os.path.join(ROOT, "data", "cleaned")
os.makedirs(CLEAN_DIR, exist_ok=True)

pd.set_option("display.width", 120)
pd.set_option("display.max_columns", 30)


def banner(title):
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


# --------------------------------------------------------------------------- #
# 1. Load
# --------------------------------------------------------------------------- #
def load_raw():
    banner("1. LOAD RAW DATA")
    df = pd.read_csv(RAW)
    print(f"Loaded {len(df):,} rows, {df.shape[1]} columns")
    print("\nMissing values per column (top offenders):")
    miss = df.isna().sum()
    print(miss[miss > 0].sort_values(ascending=False).to_string())
    return df


# --------------------------------------------------------------------------- #
# 2. Standardise text
# --------------------------------------------------------------------------- #
def standardise_text(df):
    banner("2. STANDARDISE TEXT (trim + casing)")
    text_cols = ["Customer Name", "Gender", "Country", "State", "City",
                 "Product Name", "Category", "Sub-Category", "Brand",
                 "Payment Method", "Shipping Mode"]
    for c in text_cols:
        df[c] = df[c].astype("string").str.strip()

    # Gender arrived as 'MALE', ' Female ', etc. -> canonical Title case.
    df["Gender"] = (df["Gender"].str.title()
                    .replace({"M": "Male", "F": "Female"}))
    print("Gender values after standardisation:",
          df["Gender"].dropna().unique().tolist())
    return df


# --------------------------------------------------------------------------- #
# 3. Duplicates
# --------------------------------------------------------------------------- #
def drop_duplicates(df):
    banner("3. REMOVE DUPLICATES")
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    print(f"Removed {before - len(df):,} exact duplicate rows "
          f"({before:,} -> {len(df):,})")
    return df


# --------------------------------------------------------------------------- #
# 4 & 5. Types + dates
# --------------------------------------------------------------------------- #
def fix_types_and_dates(df):
    banner("4/5. FIX TYPES & PARSE DATES")
    numeric = ["Age", "Quantity", "Unit Price", "Discount",
               "Sales", "Cost", "Profit"]
    for c in numeric:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    # Order Date was written as YYYY-MM-DD; Ship Date as DD/MM/YYYY.
    df["Order Date"] = pd.to_datetime(df["Order Date"],
                                      format="%Y-%m-%d", errors="coerce")
    df["Ship Date"] = pd.to_datetime(df["Ship Date"],
                                     format="%d/%m/%Y", errors="coerce")
    print("Dtypes after coercion:")
    print(df[numeric + ["Order Date", "Ship Date"]].dtypes.to_string())
    return df


# --------------------------------------------------------------------------- #
# 6. Invalid records
# --------------------------------------------------------------------------- #
def remove_invalid(df):
    banner("6. REMOVE INVALID RECORDS")
    before = len(df)

    bad_qty = (df["Quantity"].isna()) | (df["Quantity"] <= 0)
    bad_price = (df["Unit Price"].isna()) | (df["Unit Price"] <= 0)
    bad_age = (df["Age"] < 10) | (df["Age"] > 100)          # keep NaN for imputation
    bad_ship = df["Ship Date"] < df["Order Date"]

    print(f"  non-positive quantity : {int(bad_qty.sum()):,}")
    print(f"  non-positive price    : {int(bad_price.sum()):,}")
    print(f"  impossible age        : {int(bad_age.fillna(False).sum()):,}")
    print(f"  ship before order     : {int(bad_ship.fillna(False).sum()):,}")

    # Drop clearly broken rows; age handled by nulling then imputing (below).
    drop_mask = bad_qty | bad_price | bad_ship.fillna(False)
    df = df.loc[~drop_mask].reset_index(drop=True)
    df.loc[(df["Age"] < 10) | (df["Age"] > 100), "Age"] = np.nan
    print(f"Dropped {before - len(df):,} invalid rows "
          f"({before:,} -> {len(df):,})")
    return df


# --------------------------------------------------------------------------- #
# 7. Missing values
# --------------------------------------------------------------------------- #
def handle_missing(df):
    banner("7. HANDLE MISSING VALUES")
    # Age -> median (robust to the impossible values we just nulled).
    age_median = int(df["Age"].median())
    df["Age"] = df["Age"].fillna(age_median).astype(int)
    print(f"  Age            -> filled with median ({age_median})")

    # Discount -> 0 (a missing discount most plausibly means 'no discount').
    df["Discount"] = df["Discount"].fillna(0.0)
    print("  Discount       -> filled with 0.0 (no promo)")

    # Payment Method -> mode.
    pm_mode = df["Payment Method"].mode(dropna=True)[0]
    df["Payment Method"] = df["Payment Method"].fillna(pm_mode)
    print(f"  Payment Method -> filled with mode ('{pm_mode}')")

    # City missing -> fill from the customer's most common city; else 'Unknown'.
    city_map = (df.dropna(subset=["City"])
                  .groupby("Customer ID")["City"]
                  .agg(lambda s: s.value_counts().index[0]))
    mask = df["City"].isna()
    df.loc[mask, "City"] = df.loc[mask, "Customer ID"].map(city_map)
    df["City"] = df["City"].fillna("Unknown")
    print("  City           -> back-filled from customer history")

    # Ship Date missing -> Order Date + median delivery lag.
    lag = (df["Ship Date"] - df["Order Date"]).dt.days
    median_lag = int(lag.median())
    mask = df["Ship Date"].isna()
    df.loc[mask, "Ship Date"] = (df.loc[mask, "Order Date"]
                                 + pd.to_timedelta(median_lag, unit="D"))
    print(f"  Ship Date      -> Order Date + median lag ({median_lag}d)")

    remaining = int(df.isna().sum().sum())
    print(f"Remaining missing cells: {remaining}")
    return df


# --------------------------------------------------------------------------- #
# 8. Outliers
# --------------------------------------------------------------------------- #
def handle_outliers(df):
    banner("8. DETECT & HANDLE OUTLIERS (Quantity, Q3 + 3 x IQR cap)")
    # Most orders hold 1-2 items, so the usual 1.5 x IQR fence (3.5) would cap
    # genuine orders of 4-5 items. The 3 x IQR "extreme outlier" fence keeps
    # them and still catches the 500-2,000 unit data-entry errors.
    q1, q3 = df["Quantity"].quantile([0.25, 0.75])
    iqr = q3 - q1
    upper = q3 + 3 * iqr
    n_out = int((df["Quantity"] > upper).sum())
    print(f"  Q1={q1}  Q3={q3}  IQR={iqr}  upper bound={upper:.1f}")
    print(f"  {n_out:,} quantity outliers capped to {upper:.0f}")
    df["Quantity"] = df["Quantity"].clip(upper=upper).astype(int)
    return df


# --------------------------------------------------------------------------- #
# 9. Recompute financials
# --------------------------------------------------------------------------- #
def recompute_financials(df):
    banner("9. RECOMPUTE FINANCIALS (keep Sales/Cost/Profit consistent)")
    # After capping quantities and fixing discounts, recompute so the money
    # columns always reconcile: Sales = Qty * Price * (1 - Discount).
    df["Sales"] = (df["Quantity"] * df["Unit Price"]
                   * (1 - df["Discount"])).round(2)
    # Preserve original cost-per-unit ratio where possible; else derive.
    df["Cost"] = (df["Cost"] / df["Quantity"].replace(0, np.nan)) \
        .fillna(df["Unit Price"] * 0.7)
    df["Cost"] = (df["Cost"] * df["Quantity"]).round(2)
    df["Profit"] = (df["Sales"] - df["Cost"]).round(2)
    print("  Recomputed Sales, Cost, Profit.")
    print(f"  Total Sales : Rs {df['Sales'].sum():,.0f}")
    print(f"  Total Profit: Rs {df['Profit'].sum():,.0f}")
    return df


# --------------------------------------------------------------------------- #
# 10. Feature engineering
# --------------------------------------------------------------------------- #
def engineer_features(df):
    banner("10. ENGINEER CALCULATED COLUMNS")
    df["Profit Margin"] = np.where(df["Sales"] > 0,
                                   (df["Profit"] / df["Sales"] * 100).round(2),
                                   0.0)
    df["Year"] = df["Order Date"].dt.year
    df["Month"] = df["Order Date"].dt.month
    df["Month Name"] = df["Order Date"].dt.month_name()
    df["Quarter"] = "Q" + df["Order Date"].dt.quarter.astype(str)
    df["Weekday"] = df["Order Date"].dt.day_name()
    df["Delivery Days"] = (df["Ship Date"] - df["Order Date"]).dt.days

    bins = [0, 25, 35, 45, 60, 200]
    labels = ["18-25", "26-35", "36-45", "46-60", "60+"]
    df["Customer Age Group"] = pd.cut(df["Age"], bins=bins, labels=labels,
                                      right=True)

    # Order value bands in rupees.
    ov_bins = [-1, 1_000, 5_000, 20_000, 1e12]
    ov_labels = ["Low (<1K)", "Medium (1K-5K)",
                 "High (5K-20K)", "Premium (20K+)"]
    df["Order Value Segment"] = pd.cut(df["Sales"], bins=ov_bins,
                                       labels=ov_labels)
    print("  Added: Profit Margin, Year, Month, Month Name, Quarter, Weekday,")
    print("         Delivery Days, Customer Age Group, Order Value Segment")
    return df


# --------------------------------------------------------------------------- #
# 11. Validate + write
# --------------------------------------------------------------------------- #
def validate_and_write(df):
    banner("11. FINAL VALIDATION & EXPORT")
    assert (df["Quantity"] > 0).all(), "quantity check failed"
    assert (df["Unit Price"] > 0).all(), "price check failed"
    assert (df["Ship Date"] >= df["Order Date"]).all(), "date order failed"
    assert df.isna().sum().sum() == 0, "unexpected missing values remain"
    print("  All integrity checks passed.")

    col_order = [
        "Order ID", "Customer ID", "Customer Name", "Gender", "Age",
        "Customer Age Group", "Country", "State", "City",
        "Product ID", "Product Name", "Category", "Sub-Category", "Brand",
        "Quantity", "Unit Price", "Discount", "Sales", "Cost", "Profit",
        "Profit Margin", "Order Value Segment",
        "Order Date", "Ship Date", "Delivery Days",
        "Year", "Quarter", "Month", "Month Name", "Weekday",
        "Payment Method", "Shipping Mode",
    ]
    df = df[col_order]

    csv_out = os.path.join(CLEAN_DIR, "ecommerce_sales_clean.csv")
    df.to_csv(csv_out, index=False)
    print(f"  CSV written : {csv_out}  ({len(df):,} rows)")

    try:
        xlsx_out = os.path.join(CLEAN_DIR, "ecommerce_sales_clean.xlsx")
        df.to_excel(xlsx_out, index=False, sheet_name="Sales")
        print(f"  Excel written: {xlsx_out}")
    except Exception as e:  # noqa: BLE001
        print(f"  (Excel export skipped: {e})")

    return df


def main():
    df = load_raw()
    df = standardise_text(df)
    df = drop_duplicates(df)
    df = fix_types_and_dates(df)
    df = remove_invalid(df)
    df = handle_missing(df)
    df = handle_outliers(df)
    df = recompute_financials(df)
    df = engineer_features(df)
    df = validate_and_write(df)

    banner("DONE — cleaning summary")
    print(f"Final shape: {df.shape[0]:,} rows x {df.shape[1]} columns")
    print(f"Date range : {df['Order Date'].min().date()} "
          f"-> {df['Order Date'].max().date()}")
    print(f"Customers  : {df['Customer ID'].nunique():,}")
    print(f"Products   : {df['Product ID'].nunique():,}")


if __name__ == "__main__":
    main()
