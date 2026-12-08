"""Analytics queries. Aggregation runs in the database through the Django ORM
(indexed filters, SUM / COUNT DISTINCT, Trunc* grouping); the statistical
models (forecast, anomalies, RFM, Pareto) reuse ``python/analysis.py``."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncQuarter, TruncWeek, TruncYear

import analysis as A  # python/analysis.py (path set up in services/__init__)

from ..models import Dataset, SalesRecord

FILTER_FIELDS = ["category", "sub_category", "product", "region", "payment_method"]
DRILL_LEVELS = ["category", "sub_category", "product"]
GRAINS = {"day": TruncDay, "week": TruncWeek, "month": TruncMonth, "quarter": TruncQuarter, "year": TruncYear}
MONTHS = A.MONTHS


# ----------------------------------------------------------------------------- basics
def base_qs(dataset: Dataset, start: date | None = None, end: date | None = None, filters: dict | None = None):
    qs = SalesRecord.objects.filter(dataset=dataset)
    if start:
        qs = qs.filter(order_date__gte=start)
    if end:
        qs = qs.filter(order_date__lte=end)
    for f, v in (filters or {}).items():
        if f in FILTER_FIELDS and v:
            qs = qs.filter(**{f: v})
    return qs


def _agg():
    return dict(sales=Sum("sales"), profit=Sum("profit"), orders=Count("order_id", distinct=True),
                units=Sum("quantity"),
                customers=Count("customer", distinct=True, filter=~Q(customer="Unknown")))


def kpis(qs) -> dict:
    a = qs.aggregate(**_agg())
    sales, orders = a["sales"] or 0.0, a["orders"] or 0
    profit = a["profit"]
    return {
        "sales": sales, "profit": profit, "orders": orders, "units": a["units"] or 0,
        "customers": a["customers"] or 0,
        "aov": sales / orders if orders else 0.0,
        "margin": (profit / sales * 100) if (profit is not None and sales) else None,
    }


def pct_change(cur, prev):
    if cur is None or prev in (None, 0):
        return None
    return (cur - prev) / abs(prev) * 100


def shift_year(d: date, years: int = -1) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:            # 29 Feb
        return d.replace(year=d.year + years, day=28)


def compare(dataset, start: date, end: date, filters=None) -> dict:
    """Current range vs the previous range of equal length, and vs the same range last year."""
    days = (end - start).days + 1
    p_end = start - timedelta(days=1)
    p_start = p_end - timedelta(days=days - 1)
    y_start, y_end = shift_year(start), shift_year(end)
    cur = kpis(base_qs(dataset, start, end, filters))
    prev = kpis(base_qs(dataset, p_start, p_end, filters))
    yoy = kpis(base_qs(dataset, y_start, y_end, filters))
    keys = ["sales", "profit", "orders", "customers", "aov", "units"]
    has_prev = prev["orders"] > 0
    has_yoy = yoy["orders"] > 0
    return {
        "current": cur, "previous": prev if has_prev else None, "last_year": yoy if has_yoy else None,
        "previous_range": [p_start.isoformat(), p_end.isoformat()],
        "last_year_range": [y_start.isoformat(), y_end.isoformat()],
        "change_prev": {k: pct_change(cur[k], prev[k]) for k in keys} if has_prev else {},
        "change_yoy": {k: pct_change(cur[k], yoy[k]) for k in keys} if has_yoy else {},
        "margin_pts_prev": (cur["margin"] - prev["margin"]) if has_prev and cur["margin"] is not None and prev["margin"] is not None else None,
        "margin_pts_yoy": (cur["margin"] - yoy["margin"]) if has_yoy and cur["margin"] is not None and yoy["margin"] is not None else None,
    }


# ----------------------------------------------------------------------------- time series
def auto_grain(start: date, end: date) -> str:
    days = (end - start).days + 1
    return "day" if days <= 62 else "week" if days <= 200 else "month" if days <= 1100 else "quarter"


def period_label(d: date, grain: str) -> str:
    if grain == "day":
        return d.strftime("%d %b %Y")
    if grain == "week":
        return "Wk " + d.strftime("%d %b %Y")
    if grain == "month":
        return d.strftime("%b %Y")
    if grain == "quarter":
        return f"Q{(d.month - 1) // 3 + 1} {d.year}"
    return str(d.year)


def trend(qs, grain: str) -> list[dict]:
    trunc = GRAINS[grain]
    rows = (qs.annotate(p=trunc("order_date")).values("p")
            .annotate(sales=Sum("sales"), profit=Sum("profit"), orders=Count("order_id", distinct=True))
            .order_by("p"))
    out = []
    for r in rows:
        d = r["p"].date() if hasattr(r["p"], "date") else r["p"]
        out.append({"period": d.isoformat(), "label": period_label(d, grain), "sales": r["sales"] or 0,
                    "profit": r["profit"], "orders": r["orders"]})
    return out


def fill_days(series: list[dict], start: date, end: date) -> list[dict]:
    """Insert zero rows for days without orders so daily charts and anomaly checks are honest."""
    have = {r["period"]: r for r in series}
    out, d = [], start
    while d <= end:
        k = d.isoformat()
        out.append(have.get(k, {"period": k, "label": period_label(d, "day"), "sales": 0, "profit": 0, "orders": 0}))
        d += timedelta(days=1)
    return out


def period_table(dataset, grain: str, filters=None, start=None, end=None) -> list[dict]:
    """Monthly / quarterly / yearly totals with change vs the previous period and vs a year earlier."""
    rows = trend(base_qs(dataset, start, end, filters), grain)
    by = {r["period"]: r for r in rows}
    out = []
    for i, r in enumerate(rows):
        d = date.fromisoformat(r["period"])
        prev = rows[i - 1] if i else None
        ly = by.get(shift_year(d).isoformat()) if grain != "year" else prev
        sales, profit = r["sales"], r["profit"]
        out.append({**r, "margin": (profit / sales * 100) if profit is not None and sales else None,
                    "aov": sales / r["orders"] if r["orders"] else 0,
                    "change_prev": pct_change(sales, prev["sales"]) if prev else None,
                    "change_yoy": pct_change(sales, ly["sales"]) if ly else None})
    return out


# ----------------------------------------------------------------------------- breakdowns
def breakdown(qs, dim: str, limit: int = 10) -> list[dict]:
    total = qs.aggregate(s=Sum("sales"))["s"] or 0
    rows = (qs.values(dim).annotate(sales=Sum("sales"), profit=Sum("profit"), orders=Count("order_id", distinct=True))
            .order_by("-sales"))
    rows = list(rows)
    out = [{"name": r[dim], "sales": r["sales"] or 0, "profit": r["profit"], "orders": r["orders"],
            "share": (r["sales"] or 0) / total * 100 if total else 0,
            "margin": (r["profit"] / r["sales"] * 100) if r["profit"] is not None and r["sales"] else None}
           for r in rows[:limit]]
    if len(rows) > limit:
        rest = rows[limit:]
        s = sum(r["sales"] or 0 for r in rest)
        out.append({"name": f"Other ({len(rest)})", "sales": s, "profit": None, "orders": sum(r["orders"] for r in rest),
                    "share": s / total * 100 if total else 0, "margin": None, "other": True})
    return out


def drill(qs, path: dict) -> dict:
    """Category → sub-category → product drill-down. ``path`` holds the chosen parents."""
    level = 0
    for i, lv in enumerate(DRILL_LEVELS[:-1]):
        if path.get(lv):
            qs = qs.filter(**{lv: path[lv]})
            level = i + 1
        else:
            break
    dim = DRILL_LEVELS[level]
    return {"level": dim, "path": {k: path[k] for k in DRILL_LEVELS[:level]}, "rows": breakdown(qs, dim, limit=15),
            "can_drill": level < len(DRILL_LEVELS) - 1}


# ----------------------------------------------------------------------------- models
def to_frame(qs) -> pd.DataFrame:
    """Records as the DataFrame shape ``analysis.py`` expects."""
    df = pd.DataFrame.from_records(qs.values_list("order_id", "order_date", "customer", "product", "sales", "profit",
                                                  "discount"),
                                   columns=["Order ID", "Order Date", "Customer ID", "Product Name", "Sales", "Profit",
                                            "Discount"])
    df["Order Date"] = pd.to_datetime(df["Order Date"])
    df["Year"], df["Month"] = df["Order Date"].dt.year, df["Order Date"].dt.month
    return df


def forecast_block(dataset, filters=None, horizon: int = 6) -> dict | None:
    rows = trend(base_qs(dataset, None, None, filters), "month")
    if len(rows) < 6:
        return None
    keys = [date.fromisoformat(r["period"]) for r in rows]
    s = pd.Series([r["sales"] for r in rows], index=[d.year * 12 + d.month - 1 for d in keys])
    s = s.reindex(range(s.index.min(), s.index.max() + 1), fill_value=0.0)
    fc = A.forecast(s, horizon)
    S = fc.model.seasonal_index
    return {
        "history": [{"label": A.month_label(int(k)), "sales": float(v)} for k, v in s.items()],
        "forecast": fc.rows.to_dict("records"),
        "mape": fc.mape, "seasonal": fc.model.seasonal,
        "peak_month": MONTHS[int(S.argmax())] if fc.model.seasonal else None,
        "low_month": MONTHS[int(S.argmin())] if fc.model.seasonal else None,
        "peak_index": float(S.max()) if fc.model.seasonal else None,
        "trend_pct_per_month": float(fc.model.b / (s.mean() or 1) * 100),
        "anomalies": fc.anomalies,
    }


def complete_periods(series: list[dict], grain: str, start: date, end: date, data_end: date | None = None) -> list[dict]:
    """Drop partial first/last weeks so a 1-day 'week' isn't mistaken for a sales collapse."""
    if grain != "week" or not series:
        return series
    out = list(series)
    if start.weekday() != 0:
        out = out[1:]
    last_day = min(end, data_end) if data_end else end
    if out and date.fromisoformat(out[-1]["period"]) + timedelta(days=6) > last_day:
        out = out[:-1]
    return out


def anomalies(series: list[dict], threshold: float = 3.5) -> list[dict]:
    if len(series) < 7:
        return []
    s = pd.Series([r["sales"] for r in series], index=[r["label"] for r in series])
    res = A.detect_anomalies(s, threshold=threshold)
    return [{"label": r.period, "actual": float(r.actual), "expected": float(r.expected), "score": float(r.score),
             "direction": r.direction} for r in res.itertuples()]


def rfm_window(dataset, end: date, filters=None):
    """RFM needs a behavioural window; use the 12 months up to ``end`` regardless of the report range."""
    return base_qs(dataset, end - timedelta(days=364), end, filters)


def rfm_block(qs) -> dict | None:
    df = to_frame(qs)
    if df["Customer ID"].ne("Unknown").sum() < 10:
        return None
    table = A.rfm(df)
    summ = A.rfm_summary(table)
    return {"segments": [{"name": n, "customers": int(r.customers), "revenue_share": float(r.revenue_share_pct),
                          "customer_share": float(r.customer_share_pct), "avg_spend": float(r.avg_spend) if r.customers else 0,
                          "action": r.action} for n, r in summ.iterrows()],
            "customers": int(len(table))}


def pareto_block(qs) -> dict | None:
    df = to_frame(qs)
    df = df[df["Product Name"] != "Unknown"]
    if df.empty:
        return None
    p = A.pareto(df)
    counts = p["class"].value_counts()
    return {"products": int(len(p)), "a_count": int(counts.get("A", 0)), "b_count": int(counts.get("B", 0)),
            "c_count": int(counts.get("C", 0)),
            "a_share": float(p.loc[p["class"] == "A", "share_pct"].sum()),
            **{f"{c.lower()}_revenue": float(p.loc[p["class"] == c, "revenue"].sum()) for c in "ABC"},
            "top": [{"name": n, "sales": float(r.revenue), "cumulative": float(r.cumulative_pct), "cls": r["class"]}
                    for n, r in p.head(25).iterrows()]}


def discount_block(qs) -> list[dict] | None:
    if not qs.filter(profit__isnull=False).exists():
        return None
    df = pd.DataFrame.from_records(qs.filter(profit__isnull=False).values_list("discount", "sales", "profit"),
                                   columns=["Discount", "Sales", "Profit"])
    b = A.discount_bands(df)
    return [{"band": str(k), "orders": int(r.orders), "avg_margin": None if pd.isna(r.avg_margin_pct) else float(r.avg_margin_pct),
             "sales": float(r.sales)} for k, r in b.iterrows()]


# ----------------------------------------------------------------------------- composite
def overview(dataset: Dataset, start: date, end: date, filters=None, grain: str | None = None) -> dict:
    grain = grain if grain in GRAINS else auto_grain(start, end)
    qs = base_qs(dataset, start, end, filters)
    series = trend(qs, grain)
    if grain == "day":
        series = fill_days(series, start, end)
    cmp_ = compare(dataset, start, end, filters)
    return {
        "range": {"start": start.isoformat(), "end": end.isoformat(), "days": (end - start).days + 1},
        "filters": filters or {}, "grain": grain, "currency": dataset.currency,
        "has_profit": dataset.has("profit"),
        "kpis": cmp_,
        "trend": series,
        "anomalies": anomalies(complete_periods(series, grain, start, end, dataset.date_max)) if grain in ("day", "week") else [],
        "categories": breakdown(qs, "category", 8) if dataset.has("category") else [],
        "regions": breakdown(qs, "region", 12) if dataset.has("region") else [],
        "payments": breakdown(qs, "payment_method", 8) if dataset.has("payment_method") else [],
    }


def filter_options(dataset: Dataset) -> dict:
    out = {}
    for f in ["category", "sub_category", "region", "payment_method"]:
        if dataset.has(f):
            out[f] = list(SalesRecord.objects.filter(dataset=dataset).exclude(**{f: "Unknown"})
                          .values_list(f, flat=True).distinct().order_by(f)[:300])
    return out
