"""
analysis.py
-----------
Reusable analytics for the E-commerce Sales Analytics project.

The same methods power the browser dashboard (JavaScript) and the automated
report (``generate_report.py``), so the numbers in both always agree:

* ``kpis``            headline metrics with year-over-year change
* ``monthly_sales``   a gap-free monthly revenue series
* ``forecast``        seasonal-trend forecast with a 95% interval and a backtest
* ``rfm``             RFM scoring (quintiles 1-5) and customer segments
* ``pareto``          ABC classification of products (80 / 95 % cut-offs)
* ``discount_bands``  profit margin (total profit / total sales) by discount band

Every function takes a cleaned DataFrame (see ``data_cleaning.py``) and returns
plain pandas / Python objects, so it can be reused in notebooks, tests or APIs.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

SEGMENTS = [
    ("Champions", "Reward them: loyalty perks, early access and referral offers"),
    ("Loyal", "Upsell premium products and ask for reviews"),
    ("Promising", "Onboarding offers that drive a second purchase"),
    ("Needs attention", "Personalised recommendations and time-limited offers"),
    ("At risk", "Win-back campaign before they churn"),
    ("Hibernating", "Low-cost reactivation emails only"),
]


def load_clean(path: str) -> pd.DataFrame:
    """Load the cleaned CSV with proper dtypes."""
    df = pd.read_csv(path, parse_dates=["Order Date", "Ship Date"])
    df["Year"] = df["Order Date"].dt.year
    df["Month"] = df["Order Date"].dt.month
    return df


def month_label(key: int) -> str:
    """``key`` is ``year * 12 + month - 1``."""
    return f"{MONTHS[key % 12]} {key // 12}"


# --------------------------------------------------------------------------- #
# KPIs
# --------------------------------------------------------------------------- #
def kpis(df: pd.DataFrame, year: int | None = None) -> dict:
    """Headline KPIs for ``year`` (or all data) plus change vs the prior year."""
    def calc(d: pd.DataFrame) -> dict:
        sales, profit = float(d["Sales"].sum()), float(d["Profit"].sum())
        orders = int(d["Order ID"].nunique())
        return {
            "sales": sales,
            "profit": profit,
            "orders": orders,
            "customers": int(d["Customer ID"].nunique()),
            "aov": sales / orders if orders else 0.0,
            "margin_pct": profit / sales * 100 if sales else 0.0,
        }

    cur = calc(df if year is None else df[df["Year"] == year])
    out = {"current": cur, "previous": None, "change_pct": {}}
    if year is not None and (df["Year"] == year - 1).any():
        prev = calc(df[df["Year"] == year - 1])
        out["previous"] = prev
        out["change_pct"] = {k: (cur[k] - prev[k]) / abs(prev[k]) * 100
                             for k in cur if prev[k] and k != "margin_pct"}
        out["change_pct"]["margin_pts"] = cur["margin_pct"] - prev["margin_pct"]
    return out


# --------------------------------------------------------------------------- #
# Forecasting
# --------------------------------------------------------------------------- #
def monthly_sales(df: pd.DataFrame) -> pd.Series:
    """Revenue per month, indexed by month key, with empty months filled as 0."""
    key = df["Order Date"].dt.year * 12 + df["Order Date"].dt.month - 1
    s = df.groupby(key)["Sales"].sum()
    return s.reindex(range(int(s.index.min()), int(s.index.max()) + 1), fill_value=0.0)


def _linfit(y: np.ndarray) -> tuple[float, float]:
    t = np.arange(len(y), dtype=float)
    n = len(y)
    d = n * (t * t).sum() - t.sum() ** 2
    b = (n * (t * y).sum() - t.sum() * y.sum()) / d if d else 0.0
    return (y.sum() - b * t.sum()) / n, b


@dataclass
class Model:
    a: float
    b: float
    seasonal_index: np.ndarray
    m0: int
    sd: float
    residuals: np.ndarray
    seasonal: bool

    def fit(self, i: int | np.ndarray):
        i = np.asarray(i)
        return (self.a + self.b * i) * self.seasonal_index[(self.m0 + i) % 12]


def fit_model(y: np.ndarray, m0: int) -> Model:
    """Multiplicative seasonal-trend model ``(a + b*t) * S[month]``.

    Seasonal indices need 24+ months; with less history the model is a plain
    linear trend. ``m0`` is the calendar month (0-11) of ``y[0]``.
    """
    y = np.asarray(y, dtype=float)
    n = len(y)
    seasonal = n >= 24
    S = np.ones(12)
    if seasonal:
        a, b = _linfit(y)
        trend = a + b * np.arange(n)
        sums, cnt = np.zeros(12), np.zeros(12)
        for i, (v, tr) in enumerate(zip(y, trend)):
            if tr > 0:
                c = (m0 + i) % 12
                sums[c] += v / tr
                cnt[c] += 1
        S = np.where(cnt > 0, sums / np.maximum(cnt, 1), 1.0)
        S = S / S.mean()
    des = y / S[(m0 + np.arange(n)) % 12]
    a, b = _linfit(des)
    model = Model(a, b, S, m0, 0.0, np.zeros(n), seasonal)
    res = y - model.fit(np.arange(n))
    model.residuals = res
    model.sd = math.sqrt((res ** 2).sum() / max(1, n - 2))
    return model


@dataclass
class Forecast:
    model: Model
    history: pd.Series
    rows: pd.DataFrame
    mape: float | None
    anomalies: list = field(default_factory=list)


def forecast(series: pd.Series, horizon: int = 6, z_anomaly: float = 2.2) -> Forecast:
    """Forecast ``horizon`` months ahead with a 95% interval, a hold-out
    backtest (MAPE on the last ``horizon`` months) and anomaly flags."""
    y = series.to_numpy(dtype=float)
    first_key = int(series.index[0])
    m0 = first_key % 12
    model = fit_model(y, m0)
    n = len(y)
    rows = []
    for k in range(horizon):
        v = max(0.0, float(model.fit(n + k)))
        w = 1.96 * model.sd * math.sqrt(1 + (k + 1) / n)
        rows.append({"month": month_label(first_key + n + k), "forecast": v,
                     "low_95": max(0.0, v - w), "high_95": v + w})

    mape = None
    if n >= horizon + 12:
        train = series.iloc[: n - horizon]
        bt = forecast(train, horizon, z_anomaly).rows["forecast"].to_numpy()
        actual = y[n - horizon:]
        ok = actual > 0
        if ok.any():
            mape = float(np.mean(np.abs(bt[ok] - actual[ok]) / actual[ok]) * 100)

    anomalies = []
    if model.sd:
        for i, r in enumerate(model.residuals):
            z = r / model.sd
            if abs(z) >= z_anomaly:
                anomalies.append({"month": month_label(first_key + i), "z": float(z),
                                  "actual": float(y[i]), "expected": float(model.fit(i))})
    return Forecast(model, series, pd.DataFrame(rows), mape, anomalies)


def detect_anomalies(series: pd.Series, threshold: float = 3.5, window: int = 15) -> pd.DataFrame:
    """Flag points that deviate strongly from their local level.

    Uses a centred rolling median as the expected value and the modified
    z-score (0.6745 × deviation / MAD) so a few extreme points cannot hide
    themselves by inflating the standard deviation. Works for daily or
    monthly series; returns one row per anomaly.
    """
    s = series.astype(float)
    if len(s) < 7:
        return pd.DataFrame(columns=["period", "actual", "expected", "score", "direction"])
    w = min(window, len(s) if len(s) % 2 else len(s) - 1)
    expected = s.rolling(w, center=True, min_periods=3).median()
    dev = s - expected
    mad = (dev - dev.median()).abs().median()
    if not mad:
        mad = dev.abs().mean() or 1.0
    score = 0.6745 * dev / mad
    hit = score.abs() >= threshold
    return pd.DataFrame({
        "period": s.index[hit],
        "actual": s[hit].to_numpy(),
        "expected": expected[hit].to_numpy(),
        "score": score[hit].round(2).to_numpy(),
        "direction": np.where(score[hit] > 0, "above", "below"),
    })


# --------------------------------------------------------------------------- #
# RFM segmentation
# --------------------------------------------------------------------------- #
def _quintile(values: np.ndarray, low_is_better: bool) -> np.ndarray:
    """Score 1-5 by percentile rank; ties share a score."""
    so = np.sort(values)
    n = len(so)
    if low_is_better:
        count = n - np.searchsorted(so, values, side="left")   # values >= v
    else:
        count = np.searchsorted(so, values, side="right")      # values <= v
    return np.maximum(1, (5 * count + n - 1) // n).astype(int)  # ceil(5*count/n), exact


def rfm(df: pd.DataFrame) -> pd.DataFrame:
    """One row per customer with Recency (months since last order),
    Frequency (distinct orders), Monetary (revenue), R/F/M scores and segment."""
    d = df[df["Customer ID"].astype(str) != "Unknown"]
    key = d["Order Date"].dt.year * 12 + d["Order Date"].dt.month - 1
    g = d.assign(_k=key).groupby("Customer ID")
    out = pd.DataFrame({
        "recency_months": int(key.max()) - g["_k"].max(),
        "frequency": g["Order ID"].nunique(),
        "monetary": g["Sales"].sum(),
    })
    out["R"] = _quintile(out["recency_months"].to_numpy(), True)
    out["F"] = _quintile(out["frequency"].to_numpy(), False)
    out["M"] = _quintile(out["monetary"].to_numpy(), False)
    fm = (out["F"] + out["M"]) / 2
    r = out["R"]
    seg = np.select(
        [(r >= 4) & (fm >= 4), (r >= 3) & (fm >= 3), r >= 4, (r <= 2) & (fm >= 3), r <= 2],
        [0, 1, 2, 4, 5], default=3)
    out["segment"] = [SEGMENTS[s][0] for s in seg]
    out["action"] = [SEGMENTS[s][1] for s in seg]
    return out.sort_values("monetary", ascending=False)


def rfm_summary(table: pd.DataFrame) -> pd.DataFrame:
    total_rev, total_n = table["monetary"].sum(), len(table)
    s = (table.groupby("segment")
         .agg(customers=("monetary", "size"), revenue=("monetary", "sum"),
              avg_recency_months=("recency_months", "mean")))
    s = s.reindex([name for name, _ in SEGMENTS], fill_value=0)
    s["customer_share_pct"] = s["customers"] / total_n * 100
    s["revenue_share_pct"] = s["revenue"] / total_rev * 100
    s["avg_spend"] = s["revenue"] / s["customers"].replace(0, np.nan)
    s["action"] = [a for _, a in SEGMENTS]
    return s


# --------------------------------------------------------------------------- #
# Pareto / ABC
# --------------------------------------------------------------------------- #
def pareto(df: pd.DataFrame, by: str = "Product Name") -> pd.DataFrame:
    """Rank items by revenue; class A = first 80 % of revenue, B = next 15 %, C = rest."""
    rev = df.groupby(by)["Sales"].sum()
    rev = rev[rev > 0].sort_values(ascending=False)
    total = rev.sum()
    cum = rev.cumsum() / total * 100
    prev = cum.shift(fill_value=0)
    cls = np.where(prev < 80, "A", np.where(prev < 95, "B", "C"))
    return pd.DataFrame({"revenue": rev, "share_pct": rev / total * 100,
                         "cumulative_pct": cum, "class": cls})


# --------------------------------------------------------------------------- #
# Discounts
# --------------------------------------------------------------------------- #
def discount_bands(df: pd.DataFrame) -> pd.DataFrame:
    """Profit margin by discount band (discount stored as 0-1).

    ``avg_margin_pct`` is total profit / total sales x 100 for the band, so a
    Rs 50,000 order counts for more than a Rs 500 one (same as the dashboard).
    """
    d = df[df["Sales"] != 0].copy()
    pct = (d["Discount"] * 100 if d["Discount"].max() <= 1 else d["Discount"]).round()
    bins = [-1, 0, 10, 20, 30, 1000]
    labels = ["0%", "1-10%", "11-20%", "21-30%", "31%+"]
    d["band"] = pd.cut(pct, bins=bins, labels=labels)
    g = d.groupby("band", observed=False).agg(orders=("Sales", "size"),
                                              profit=("Profit", "sum"),
                                              sales=("Sales", "sum"))
    g["avg_margin_pct"] = (g["profit"] / g["sales"].where(g["sales"] != 0) * 100)
    return g[["orders", "avg_margin_pct", "sales"]]
