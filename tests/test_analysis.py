"""Unit tests for python/analysis.py and the SQL layer.

Run:  python -m pytest -q
"""

import os
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "python"))

import analysis as A  # noqa: E402
import load_to_sql as S  # noqa: E402

CLEAN = os.path.join(ROOT, "data", "cleaned", "ecommerce_sales_clean.csv")


def make_orders(n_months=36, seed=0):
    """Small synthetic order table with a trend and a November/December peak."""
    rng = np.random.default_rng(seed)
    rows, oid = [], 0
    for k in range(n_months):
        year, month = 2021 + k // 12, k % 12 + 1
        base = 1000 + 10 * k
        base *= 1.8 if month in (11, 12) else 1.0
        for _ in range(20):
            oid += 1
            sales = base / 20 * rng.uniform(0.9, 1.1)
            rows.append({"Order ID": f"O{oid}", "Customer ID": f"C{rng.integers(1, 60)}",
                         "Order Date": pd.Timestamp(year, month, 15), "Sales": sales,
                         "Profit": sales * 0.2, "Discount": rng.choice([0, 0.1, 0.2, 0.35]),
                         "Product Name": f"P{rng.integers(1, 15)}", "Category": "X"})
    df = pd.DataFrame(rows)
    df["Year"], df["Month"] = df["Order Date"].dt.year, df["Order Date"].dt.month
    return df


# ------------------------------------------------------------------ forecasting
def test_forecast_recovers_trend_and_seasonality():
    df = make_orders()
    fc = A.forecast(A.monthly_sales(df), horizon=6)
    assert fc.model.seasonal
    S_ = fc.model.seasonal_index
    assert np.isclose(S_.mean(), 1.0)
    assert A.MONTHS[S_.argmax()] in ("Nov", "Dec")
    assert fc.model.b > 0                               # upward trend detected
    assert len(fc.rows) == 6
    assert (fc.rows["low_95"] <= fc.rows["forecast"]).all()
    assert (fc.rows["forecast"] <= fc.rows["high_95"]).all()
    assert fc.mape is not None and fc.mape < 10         # well-specified data → accurate


def test_forecast_without_two_years_is_linear():
    fc = A.forecast(A.monthly_sales(make_orders(n_months=14)))
    assert not fc.model.seasonal
    assert fc.mape is None                              # too short to backtest


def test_monthly_sales_fills_gaps():
    df = make_orders(n_months=6)
    df = df[df["Month"] != 3]
    s = A.monthly_sales(df)
    assert len(s) == 6 and (s == 0).sum() == 1


# ------------------------------------------------------------------ RFM
def test_quintile_scores_are_bounded_and_monotonic():
    v = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    hi = A._quintile(v, low_is_better=False)
    lo = A._quintile(v, low_is_better=True)
    assert hi.min() == 1 and hi.max() == 5 and (np.diff(hi) >= 0).all()
    assert (np.diff(lo) <= 0).all()


def test_rfm_segments_cover_every_customer():
    df = make_orders()
    table = A.rfm(df)
    assert len(table) == df["Customer ID"].nunique()
    assert set(table["segment"]) <= {name for name, _ in A.SEGMENTS}
    summ = A.rfm_summary(table)
    assert summ["customers"].sum() == len(table)
    assert np.isclose(summ["revenue_share_pct"].sum(), 100)


def test_rfm_ignores_unknown_customer():
    df = make_orders()
    df.loc[df.index[:30], "Customer ID"] = "Unknown"
    assert "Unknown" not in A.rfm(df).index


# ------------------------------------------------------------------ Pareto
def test_pareto_classes():
    df = pd.DataFrame({"Product Name": list("ABCDE"), "Sales": [50, 30, 10, 6, 4]})
    p = A.pareto(df)
    assert list(p.index) == list("ABCDE")
    assert list(p["class"]) == ["A", "A", "B", "B", "C"]
    assert np.isclose(p["cumulative_pct"].iloc[-1], 100)


# ------------------------------------------------------------------ KPIs
def test_kpis_year_over_year():
    df = make_orders()
    k = A.kpis(df, 2022)
    assert k["previous"] is not None
    cur, prev = k["current"], k["previous"]
    assert np.isclose(k["change_pct"]["sales"], (cur["sales"] - prev["sales"]) / prev["sales"] * 100)
    assert cur["orders"] == df[df["Year"] == 2022]["Order ID"].nunique()


# ------------------------------------------------------------------ real data + SQL
@pytest.mark.skipif(not os.path.exists(CLEAN), reason="cleaned dataset not available")
def test_sql_matches_pandas(tmp_path):
    df = pd.read_csv(CLEAN)
    con = S.load(str(tmp_path / "t.db"))
    q = S.parse_queries(S.QUERIES)
    assert len(q) >= 10
    kpi = pd.read_sql_query(q["kpi_by_year"], con)
    by_year = df.groupby("Year")["Sales"].sum().round(2)
    for row in kpi.itertuples():
        assert abs(row.sales - by_year[row.year]) < 0.05
    for name, sql in q.items():                          # every query runs
        assert pd.read_sql_query(sql, con) is not None, name
    con.close()


@pytest.mark.skipif(not os.path.exists(CLEAN), reason="cleaned dataset not available")
def test_cleaned_data_integrity():
    df = pd.read_csv(CLEAN, parse_dates=["Order Date", "Ship Date"])
    assert df.isna().sum().sum() == 0
    assert (df["Quantity"] > 0).all() and (df["Unit Price"] > 0).all()
    assert (df["Ship Date"] >= df["Order Date"]).all()
    recomputed = (df["Quantity"] * df["Unit Price"] * (1 - df["Discount"])).round(2)
    assert np.allclose(recomputed, df["Sales"], atol=0.02)
    assert np.allclose(df["Sales"] - df["Cost"], df["Profit"], atol=0.02)
