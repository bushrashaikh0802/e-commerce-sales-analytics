"""
generate_report.py
------------------
Automated business-insights report.

Runs the analysis module on the cleaned data and writes, in one command:

    reports/
    ├── business_insights_report.md      written findings + recommendations
    ├── figures/*.png                     charts used in the report
    └── data/
        ├── kpi_summary.json
        ├── sales_forecast.csv
        ├── rfm_customer_segments.csv
        └── product_abc_classification.csv

The findings are generated from rules over the data (no manual writing), so the
report can be re-run on a schedule (e.g. the GitHub Actions workflow) whenever
new data arrives.

Run
===
    python python/generate_report.py                    # latest year in the data
    python python/generate_report.py --year 2023 --out reports_2023
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mtick  # noqa: E402

import analysis as A  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT_INPUT = os.path.join(ROOT, "data", "cleaned", "ecommerce_sales_clean.csv")

BLUE, ORANGE, GREEN, GREY = "#257de0", "#f47230", "#00b894", "#8b93a3"
SEG_COLORS = ["#008a17", "#257de0", "#00b894", "#f2a600", "#f47230", "#ec4647"]


CUR = "₹"   # set by --currency; ₹ uses Indian grouping (12,34,567) and L / Cr


def _group(v: float) -> str:
    s = f"{abs(v):,.0f}"
    if CUR == "₹":
        n = s.replace(",", "")
        head, tail = n[:-3], n[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join(([head] if head else []) + parts + [tail]) if head or parts else tail
    return ("-" if v < 0 else "") + CUR + s


def money(v: float) -> str:
    return _group(round(v))


def short(v: float) -> str:
    units = ((1e7, "Cr"), (1e5, "L"), (1e3, "K")) if CUR == "₹" else ((1e9, "B"), (1e6, "M"), (1e3, "K"))
    for div, suf in units:
        if abs(v) >= div:
            return f"{'-' if v < 0 else ''}{CUR}{abs(v) / div:.2f}{suf}"
    return money(v)


def _style(ax, title: str, subtitle: str = ""):
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold", pad=18 if subtitle else 8)
    if subtitle:
        ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9.5, color=GREY)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#d0d4dc")
    ax.spines["bottom"].set_color("#d0d4dc")
    ax.tick_params(colors="#4a5160", labelsize=9)
    ax.grid(axis="y", color="#eceef3", linewidth=0.8)
    ax.set_axisbelow(True)


def money_axis(ax, axis="y"):
    fmt = mtick.FuncFormatter(lambda v, _: short(v).replace(".00", ""))
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


# --------------------------------------------------------------------------- #
# Figures
# --------------------------------------------------------------------------- #
def fig_forecast(fc: A.Forecast, path: str):
    hist = fc.history
    n = len(hist)
    x_hist = list(range(n))
    x_fc = list(range(n - 1, n + len(fc.rows)))
    last = float(hist.iloc[-1])
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
    ax.fill_between(x_fc, [last] + fc.rows["low_95"].tolist(), [last] + fc.rows["high_95"].tolist(),
                    color=BLUE, alpha=0.12, linewidth=0, label="95% range")
    ax.plot(x_hist, hist.values, color=BLUE, linewidth=2, label="Actual")
    ax.plot(x_fc, [last] + fc.rows["forecast"].tolist(), color=BLUE, linewidth=2,
            linestyle="--", label="Forecast")
    first = int(hist.index[0])
    for a in fc.anomalies:
        i = [A.month_label(first + k) for k in range(n)].index(a["month"])
        ax.scatter([i], [a["actual"]], color="#c42b2c", zorder=5, s=36, label="Unusual month")
    labels = [A.month_label(first + k) for k in range(n + len(fc.rows))]
    step = max(1, len(labels) // 12)
    ax.set_xticks(range(0, len(labels), step))
    ax.set_xticklabels([labels[i] for i in range(0, len(labels), step)], fontsize=8.5)
    money_axis(ax)
    ax.set_ylim(bottom=0)
    acc = f"backtest accuracy {100 - fc.mape:.1f}% (MAPE {fc.mape:.1f}%)" if fc.mape is not None else ""
    _style(ax, "Monthly sales and 6-month forecast",
           ("Seasonal trend model" if fc.model.seasonal else "Linear trend model") + (" · " + acc if acc else ""))
    h, l = ax.get_legend_handles_labels()
    uniq = dict(zip(l, h))
    ax.legend(uniq.values(), uniq.keys(), frameon=False, fontsize=8.5, loc="upper left", ncol=4)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_rfm(summary, path: str):
    fig, ax = plt.subplots(figsize=(10, 3.8), dpi=150)
    names = summary.index.tolist()[::-1]
    vals = summary["customers"].tolist()[::-1]
    bars = ax.barh(names, vals, color=SEG_COLORS[::-1], height=0.62)
    for b, (_, row) in zip(bars, summary.iloc[::-1].iterrows()):
        ax.text(b.get_width() + max(vals) * 0.01, b.get_y() + b.get_height() / 2,
                f"{int(row.customers):,} customers · {row.revenue_share_pct:.0f}% of revenue",
                va="center", fontsize=8.5, color="#4a5160")
    ax.set_xlim(0, max(vals) * 1.45)
    _style(ax, "Customer segments (RFM)", "Recency, frequency and monetary value scored 1-5 by quintile")
    ax.grid(axis="x", color="#eceef3")
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_pareto(table, path: str):
    top = table.head(30)
    colors = {"A": BLUE, "B": "#92bef0", "C": "#d3e5fa"}
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
    ax.bar(range(len(top)), top["revenue"], color=[colors[c] for c in top["class"]], width=0.8)
    money_axis(ax)
    ax2 = ax.twinx()
    ax2.plot(range(len(top)), top["cumulative_pct"], color=ORANGE, linewidth=2, marker="o", markersize=3)
    ax2.axhline(80, color=GREY, linestyle=":", linewidth=1)
    ax2.set_ylim(0, 105)
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax2.spines["top"].set_visible(False)
    ax2.tick_params(colors="#4a5160", labelsize=9)
    ax.set_xticks(range(len(top)))
    ax.set_xticklabels([n[:14] + ("…" if len(n) > 14 else "") for n in top.index], rotation=60,
                       ha="right", fontsize=7.5)
    counts = table["class"].value_counts()
    a_rev = table.loc[table["class"] == "A", "share_pct"].sum()
    _style(ax, "Pareto analysis: revenue concentration by product",
           f"{counts.get('A', 0)} of {len(table)} products generate {a_rev:.0f}% of revenue (class A)"
           + (" · top 30 shown" if len(table) > 30 else ""))
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_discount(bands, path: str):
    fig, ax = plt.subplots(figsize=(10, 3.6), dpi=150)
    vals = bands["avg_margin_pct"].fillna(0)
    ax.bar(bands.index.astype(str), vals, color=[BLUE if v >= 0 else "#c42b2c" for v in vals], width=0.55)
    for i, v in enumerate(vals):
        ax.text(i, v + (1 if v >= 0 else -3), f"{v:.1f}%", ha="center", fontsize=9, color="#4a5160")
    ax.axhline(0, color="#d0d4dc", linewidth=1)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    _style(ax, "Profit margin by discount band", "Total profit ÷ total sales in each band")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def build(input_path: str, out_dir: str, year: int | None) -> dict:
    df = A.load_clean(input_path)
    year = year or int(df["Year"].max())
    d = df[df["Year"] == year]
    fig_dir, data_dir = os.path.join(out_dir, "figures"), os.path.join(out_dir, "data")
    os.makedirs(fig_dir, exist_ok=True)
    os.makedirs(data_dir, exist_ok=True)

    k = A.kpis(df, year)
    cur, chg = k["current"], k["change_pct"]
    fc = A.forecast(A.monthly_sales(df))          # forecast uses the full history
    r = A.rfm(d)
    rs = A.rfm_summary(r)
    p = A.pareto(d)
    bands = A.discount_bands(d)
    cat = d.groupby("Category")["Sales"].sum().sort_values(ascending=False)
    region = d.groupby("State")["Sales"].sum().sort_values(ascending=False)

    fig_forecast(fc, os.path.join(fig_dir, "sales_forecast.png"))
    fig_rfm(rs, os.path.join(fig_dir, "rfm_segments.png"))
    fig_pareto(p, os.path.join(fig_dir, "pareto_products.png"))
    fig_discount(bands, os.path.join(fig_dir, "discount_margin.png"))

    fc.rows.round(2).to_csv(os.path.join(data_dir, "sales_forecast.csv"), index=False)
    r.round(2).to_csv(os.path.join(data_dir, "rfm_customer_segments.csv"), index_label="Customer ID")
    p.round(2).to_csv(os.path.join(data_dir, "product_abc_classification.csv"), index_label="Product")

    # ---- findings (rule-based) ----
    F, R = [], []
    if "sales" in chg:
        F.append(f"Sales {'grew' if chg['sales'] >= 0 else 'fell'} **{abs(chg['sales']):.1f}%** versus {year - 1} "
                 f"({money(k['previous']['sales'])} → {money(cur['sales'])}); profit changed {chg['profit']:+.1f}% "
                 f"and margin moved {chg['margin_pts']:+.1f} points to {cur['margin_pct']:.1f}%.")
    top_share = cat.iloc[0] / cat.sum() * 100
    F.append(f"**{cat.index[0]}** is the largest category with {top_share:.1f}% of sales, followed by "
             f"{cat.index[1]} ({cat.iloc[1] / cat.sum() * 100:.1f}%).")
    if top_share > 50:
        R.append(f"Revenue depends heavily on {cat.index[0]} ({top_share:.0f}% of sales). Grow the next "
                 f"categories to reduce concentration risk.")
    F.append(f"**{region.index[0]}** is the top state with {region.iloc[0] / region.sum() * 100:.1f}% of sales.")
    lo, hi = bands.iloc[0], bands.iloc[-1]
    drop = hi["avg_margin_pct"] - lo["avg_margin_pct"]
    F.append(f"Orders with a {bands.index[-1]} discount average a {hi['avg_margin_pct']:.1f}% margin versus "
             f"{lo['avg_margin_pct']:.1f}% with no discount: a **{abs(drop):.1f}-point** {'drop' if drop < 0 else 'gain'}.")
    if drop < -10:
        R.append("Deep discounts destroy margin. Cap discounts around 20% or limit them to clearance stock.")
    nxt = fc.rows.iloc[0]
    tot6 = fc.rows["forecast"].sum()
    hist = fc.history
    ly = hist.iloc[len(hist) - 12: len(hist) - 6].sum() if len(hist) >= 12 else None
    g = (tot6 - ly) / ly * 100 if ly else None
    F.append(f"The forecast for **{nxt.month}** is {money(nxt.forecast)} (95% range {short(nxt.low_95)}–"
             f"{short(nxt.high_95)}); the next six months total about {money(tot6)}"
             + (f", {'up' if g >= 0 else 'down'} {abs(g):.1f}% on the same months a year earlier." if g is not None else "."))
    S = fc.model.seasonal_index
    if fc.model.seasonal:
        R.append(f"Demand peaks in {A.MONTHS[S.argmax()]} (×{S.max():.2f} the average month) and is weakest in "
                 f"{A.MONTHS[S.argmin()]}. Plan inventory and campaigns 4–6 weeks ahead of the peak.")
    if fc.anomalies:
        F.append("Unusual months flagged by the model: " + ", ".join(
            f"{a['month']} ({'above' if a['z'] > 0 else 'below'} expected by {short(abs(a['actual'] - a['expected']))})"
            for a in fc.anomalies) + ".")
    ch, ar = rs.loc["Champions"], rs.loc["At risk"]
    F.append(f"**Champions** are {ch.customer_share_pct:.0f}% of customers but bring {ch.revenue_share_pct:.0f}% of revenue.")
    if ar.revenue_share_pct > 10:
        R.append(f"{int(ar.customers):,} **at-risk** customers hold {ar.revenue_share_pct:.0f}% of revenue. Launch a "
                 f"win-back campaign (list in `data/rfm_customer_segments.csv`).")
    R.append(f"Reward the {int(ch.customers):,} Champions with loyalty perks and referral offers.")
    nA = int((p["class"] == "A").sum())
    a_share = p.loc[p["class"] == "A", "share_pct"].sum()
    F.append(f"**{nA}** of {len(p)} products ({nA / len(p) * 100:.0f}%) generate {a_share:.0f}% of revenue (Pareto class A).")
    R.append(f"Never let the {nA} A-class products go out of stock; review the "
             f"{int((p['class'] == 'C').sum())} C-class products for delisting or bundling.")

    def tbl(head, rows):
        out = "| " + " | ".join(head) + " |\n|" + "|".join(["---"] + ["---:"] * (len(head) - 1)) + "|\n"
        return out + "\n".join("| " + " | ".join(str(c) for c in r) + " |" for r in rows) + "\n"

    def pc(key):
        return f" ({chg[key]:+.1f}%)" if key in chg else ""

    md = f"""# Sales Performance Report: {year}

*Generated automatically on {datetime.now():%d %B %Y} by `python/generate_report.py` from
`{os.path.relpath(input_path, ROOT).replace(os.sep, '/')}` ({len(df):,} rows). Findings and recommendations
are rule-based; review them before acting.*

## Headline KPIs ({year}, change vs {year - 1})

| Total sales | Total profit | Orders | Customers | Avg order value | Profit margin |
|---:|---:|---:|---:|---:|---:|
| {money(cur['sales'])}{pc('sales')} | {money(cur['profit'])}{pc('profit')} | {cur['orders']:,}{pc('orders')} | {cur['customers']:,}{pc('customers')} | {money(cur['aov'])}{pc('aov')} | {cur['margin_pct']:.1f}% ({chg.get('margin_pts', 0):+.1f} pts) |

## Key findings

{chr(10).join('- ' + f for f in F)}

## Recommendations

{chr(10).join(f'{i}. ' + x for i, x in enumerate(R, 1))}

## Sales forecast

![Sales forecast](figures/sales_forecast.png)

{tbl(['Month', 'Forecast', 'Low (95%)', 'High (95%)'], [[x.month, money(x.forecast), money(x.low_95), money(x.high_95)] for x in fc.rows.itertuples()])}
Model: {'seasonal trend, `(a + b·t) × seasonal index[month]`' if fc.model.seasonal else 'linear trend'}.
{f'Backtest: refit without the last 6 months, then scored on them: MAPE **{fc.mape:.1f}%** (accuracy {100 - fc.mape:.1f}%).' if fc.mape is not None else ''}

## Customer segments (RFM)

![RFM segments](figures/rfm_segments.png)

{tbl(['Segment', 'Customers', 'Revenue share', 'Avg spend', 'Recommended action'], [[name, f"{int(x.customers):,}", f"{x.revenue_share_pct:.1f}%", money(x.avg_spend) if x.customers else '—', x.action] for name, x in rs.iterrows()])}
## Product concentration (Pareto / ABC)

![Pareto analysis](figures/pareto_products.png)

{tbl(['Class', 'Products', 'Revenue share'], [[c, int((p['class'] == c).sum()), f"{p.loc[p['class'] == c, 'share_pct'].sum():.1f}%"] for c in 'ABC'])}
## Discount impact

![Discount vs margin](figures/discount_margin.png)

{tbl(['Discount band', 'Orders', 'Margin (profit ÷ sales)', 'Sales'], [[str(b), f"{int(x.orders):,}", f"{x.avg_margin_pct:.1f}%", money(x.sales)] for b, x in bands.iterrows()])}
## Top categories and states

{tbl(['Category', 'Sales', 'Share'], [[c, money(v), f"{v / cat.sum() * 100:.1f}%"] for c, v in cat.items()])}
{tbl(['State', 'Sales', 'Share'], [[c, money(v), f"{v / region.sum() * 100:.1f}%"] for c, v in region.head(8).items()])}
---
Data files: [`data/sales_forecast.csv`](data/sales_forecast.csv) ·
[`data/rfm_customer_segments.csv`](data/rfm_customer_segments.csv) ·
[`data/product_abc_classification.csv`](data/product_abc_classification.csv) ·
[`data/kpi_summary.json`](data/kpi_summary.json)
"""
    with open(os.path.join(out_dir, "business_insights_report.md"), "w", encoding="utf-8") as fh:
        fh.write(md)

    summary = {
        "year": year, "kpis": cur, "change_vs_previous_year_pct": chg,
        "forecast": {"model": "seasonal_trend" if fc.model.seasonal else "linear_trend",
                     "mape_pct": fc.mape, "next_6_months": fc.rows.round(2).to_dict("records"),
                     "anomalies": fc.anomalies},
        "rfm_segments": {name: {"customers": int(x.customers), "revenue_share_pct": round(float(x.revenue_share_pct), 2)}
                         for name, x in rs.iterrows()},
        "pareto": {c: int((p["class"] == c).sum()) for c in "ABC"},
        "findings": F, "recommendations": R,
    }
    with open(os.path.join(data_dir, "kpi_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, default=float)
    return summary


def main():
    ap = argparse.ArgumentParser(description="Generate the automated business-insights report.")
    ap.add_argument("--input", default=DEFAULT_INPUT, help="cleaned CSV (default: data/cleaned/...)")
    ap.add_argument("--year", type=int, default=None, help="report year (default: latest in data)")
    ap.add_argument("--out", default=os.path.join(ROOT, "reports"), help="output folder")
    ap.add_argument("--currency", default="₹", help="currency symbol for money values (default: ₹)")
    a = ap.parse_args()
    global CUR
    CUR = a.currency
    try:
        sys.stdout.reconfigure(encoding="utf-8")   # ₹ on Windows consoles
    except (AttributeError, ValueError):
        pass
    s = build(a.input, a.out, a.year)
    print(f"Report for {s['year']} written to {a.out}")
    print(f"  sales {money(s['kpis']['sales'])} · forecast MAPE {s['forecast']['mape_pct']:.1f}% · "
          f"{len(s['findings'])} findings · {len(s['recommendations'])} recommendations")


if __name__ == "__main__":
    main()
