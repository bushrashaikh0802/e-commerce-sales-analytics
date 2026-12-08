"""AI-generated insights with a deterministic fallback.

1. ``build_facts`` condenses the dataset (for a date range and filters) into a
   small JSON document of verified numbers.
2. ``generate`` asks Claude to write the executive summary, findings and
   prioritised recommendations from those facts only (structured JSON output),
   or uses the rule engine when AI is switched off, has no credentials or fails.

Both paths return the same shape, so the UI, reports and emails don't care
which one produced the text; ``source`` records which one did.
"""

from __future__ import annotations

import json
import logging
from datetime import date

from django.conf import settings

from . import metrics as M

log = logging.getLogger("analytics")

SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "description": "3-4 sentence executive summary"},
        "findings": {"type": "array", "items": {"type": "string"}},
        "recommendations": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "detail": {"type": "string"},
                "priority": {"type": "string", "enum": ["high", "medium", "low"]},
            },
            "required": ["title", "detail", "priority"],
            "additionalProperties": False,
        }},
        "risks": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["summary", "findings", "recommendations", "risks"],
    "additionalProperties": False,
}

SYSTEM = """You are a senior retail data analyst writing for a sales director.
You receive a JSON document of facts computed from the company's own sales data.
Rules:
- Use ONLY numbers that appear in the facts (you may round them). Never invent figures, causes you cannot see, or external benchmarks.
- Prefix money with the given currency symbol.
- Findings: 4-7 short, specific bullet sentences, most important first.
- Recommendations: 3-5 concrete actions tied to a finding, each with a priority.
- Risks: 0-3 items about data limits or warning signs (e.g. short history, declining trend, concentration).
- Plain business English, no markdown."""


def _r(v, n=1):
    return None if v is None else round(float(v), n)


def build_facts(dataset, start: date, end: date, filters=None) -> dict:
    qs = M.base_qs(dataset, start, end, filters)
    cmp_ = M.compare(dataset, start, end, filters)
    cur = cmp_["current"]
    facts = {
        "dataset": dataset.name, "currency": dataset.currency,
        "period": {"start": start.isoformat(), "end": end.isoformat(), "days": (end - start).days + 1},
        "filters": {k: v for k, v in (filters or {}).items() if v},
        "kpis": {**{k: _r(cur[k], 2) for k in ("sales", "profit", "aov", "margin")},
                 "orders": int(cur["orders"]), "customers": int(cur["customers"])},
        "change_vs_previous_period_pct": {k: _r(v) for k, v in cmp_["change_prev"].items()},
        "change_vs_last_year_pct": {k: _r(v) for k, v in cmp_["change_yoy"].items()},
    }
    if dataset.has("category"):
        facts["top_categories"] = [{"name": r["name"], "sales": _r(r["sales"], 0), "share_pct": _r(r["share"]),
                                    "margin_pct": _r(r["margin"])} for r in M.breakdown(qs, "category", 5)]
    if dataset.has("region"):
        facts["top_regions"] = [{"name": r["name"], "sales": _r(r["sales"], 0), "share_pct": _r(r["share"])}
                                for r in M.breakdown(qs, "region", 5)]
    if dataset.has("product"):
        facts["top_products"] = [{"name": r["name"], "sales": _r(r["sales"], 0), "share_pct": _r(r["share"])}
                                 for r in M.breakdown(qs, "product", 5)]
        p = M.pareto_block(qs)
        if p:
            facts["pareto"] = {"products": p["products"], "a_class_products": p["a_count"], "a_class_revenue_share_pct": _r(p["a_share"])}
    d = M.discount_block(qs) if dataset.has("discount") else None
    if d:
        facts["margin_by_discount_band"] = [{"band": b["band"], "avg_margin_pct": _r(b["avg_margin"]), "lines": b["orders"]}
                                            for b in d if b["orders"]]
    if dataset.has("customer"):
        r = M.rfm_block(M.rfm_window(dataset, end, filters))
        if r:
            facts["customer_segments_last_12_months"] = [
                {"segment": s["name"], "customers": s["customers"], "revenue_share_pct": _r(s["revenue_share"])}
                for s in r["segments"]]
    fc = M.forecast_block(dataset, filters)
    if fc:
        facts["forecast_next_months"] = [{"month": f["month"], "sales": _r(f["forecast"], 0), "low_95": _r(f["low_95"], 0),
                                          "high_95": _r(f["high_95"], 0)} for f in fc["forecast"][:3]]
        facts["forecast_model"] = {"seasonal": fc["seasonal"], "backtest_mape_pct": _r(fc["mape"]),
                                   "peak_month": fc["peak_month"], "low_month": fc["low_month"],
                                   "trend_pct_per_month": _r(fc["trend_pct_per_month"], 2)}
    grain = M.auto_grain(start, end)
    series = M.trend(qs, grain)
    if grain == "day":
        series = M.fill_days(series, start, end)
    an = M.anomalies(M.complete_periods(series, grain, start, end, dataset.date_max)) if grain in ("day", "week") else []
    if an:
        facts["anomalies"] = [{"period": a["label"], "actual": _r(a["actual"], 0), "expected": _r(a["expected"], 0),
                               "direction": a["direction"]} for a in an[:5]]
    return facts


# ----------------------------------------------------------------------------- rule engine
def rule_based(f: dict) -> dict:
    cur, sym = f["kpis"], f["currency"]
    money = lambda v: f"{sym}{v:,.0f}"  # noqa: E731
    F, R, risks = [], [], []
    cp, cy = f.get("change_vs_previous_period_pct", {}), f.get("change_vs_last_year_pct", {})
    summary = (f"From {f['period']['start']} to {f['period']['end']}, sales were {money(cur['sales'] or 0)} "
               f"from {cur['orders']:,} orders")
    if cur.get("profit") is not None and cur.get("margin") is not None:
        summary += f", with {money(cur['profit'])} profit ({cur['margin']:.1f}% margin)"
    summary += "."
    if cy.get("sales") is not None:
        summary += f" That is {abs(cy['sales']):.1f}% {'higher' if cy['sales'] >= 0 else 'lower'} than the same period last year."
    elif cp.get("sales") is not None:
        summary += f" That is {abs(cp['sales']):.1f}% {'higher' if cp['sales'] >= 0 else 'lower'} than the previous period."

    if cp.get("sales") is not None:
        F.append(f"Sales changed {cp['sales']:+.1f}% versus the previous period of the same length; orders {cp.get('orders') or 0:+.1f}%.")
    if cy.get("sales") is not None:
        F.append(f"Year over year, sales changed {cy['sales']:+.1f}% and average order value {cy.get('aov') or 0:+.1f}%.")
        if cy["sales"] < -5:
            R.append({"title": "Investigate the year-over-year decline", "priority": "high",
                      "detail": f"Sales are {abs(cy['sales']):.1f}% below last year. Review pricing, stock-outs and marketing spend for this period."})
    cats = f.get("top_categories") or []
    if cats:
        F.append(f"{cats[0]['name']} leads with {cats[0]['share_pct']:.1f}% of sales" +
                 (f" at a {cats[0]['margin_pct']:.1f}% margin." if cats[0].get("margin_pct") is not None else "."))
        if cats[0]["share_pct"] > 50:
            R.append({"title": "Reduce category concentration", "priority": "medium",
                      "detail": f"{cats[0]['name']} is {cats[0]['share_pct']:.0f}% of revenue. Grow {cats[1]['name'] if len(cats) > 1 else 'other categories'} to spread the risk."})
            risks.append(f"High dependence on one category ({cats[0]['name']}, {cats[0]['share_pct']:.0f}% of sales).")
        low = [c for c in cats if c.get("margin_pct") is not None]
        if len(low) > 1:
            lo = min(low, key=lambda c: c["margin_pct"])
            F.append(f"The lowest-margin top category is {lo['name']} at {lo['margin_pct']:.1f}%.")
    regs = f.get("top_regions") or []
    if regs:
        F.append(f"{regs[0]['name']} is the top region with {regs[0]['share_pct']:.1f}% of sales.")
    disc = f.get("margin_by_discount_band") or []
    if len(disc) >= 2 and disc[0]["avg_margin_pct"] is not None and disc[-1]["avg_margin_pct"] is not None:
        drop = disc[-1]["avg_margin_pct"] - disc[0]["avg_margin_pct"]
        F.append(f"Margin falls from {disc[0]['avg_margin_pct']:.1f}% at {disc[0]['band']} discount to {disc[-1]['avg_margin_pct']:.1f}% at {disc[-1]['band']}.")
        if drop < -10:
            R.append({"title": "Cap deep discounts", "priority": "high",
                      "detail": f"Orders at {disc[-1]['band']} discount earn {disc[-1]['avg_margin_pct']:.1f}% margin. Limit discounts to about 20% or to clearance stock."})
    segs = {s["segment"]: s for s in f.get("customer_segments_last_12_months") or []}
    if segs:
        ch, ar = segs.get("Champions"), segs.get("At risk")
        if ch:
            F.append(f"Over the last 12 months, Champions ({ch['customers']:,} customers) generated {ch['revenue_share_pct']:.0f}% of revenue.")
            R.append({"title": "Protect your Champions", "priority": "medium",
                      "detail": f"Offer loyalty perks and referral incentives to the {ch['customers']:,} Champions."})
        if ar and ar["revenue_share_pct"] > 10:
            R.append({"title": "Run a win-back campaign", "priority": "high",
                      "detail": f"{ar['customers']:,} at-risk customers held {ar['revenue_share_pct']:.0f}% of revenue but have not ordered recently."})
    p = f.get("pareto")
    if p:
        F.append(f"{p['a_class_products']} of {p['products']} products generate {p['a_class_revenue_share_pct']:.0f}% of revenue (Pareto A class).")
        R.append({"title": "Keep A-class products in stock", "priority": "medium",
                  "detail": f"Set safety stock for the {p['a_class_products']} products that drive most revenue."})
    fm = f.get("forecast_model")
    fn = f.get("forecast_next_months") or []
    if fm and fn:
        F.append(f"Forecast for {fn[0]['month']}: {money(fn[0]['sales'])} (95% range {money(fn[0]['low_95'])}–{money(fn[0]['high_95'])}).")
        if fm.get("peak_month"):
            R.append({"title": f"Prepare for the {fm['peak_month']} peak", "priority": "medium",
                      "detail": f"Demand peaks in {fm['peak_month']} and is weakest in {fm['low_month']}. Plan inventory and campaigns 4–6 weeks ahead."})
        if fm.get("backtest_mape_pct") is not None and fm["backtest_mape_pct"] > 20:
            risks.append(f"Forecast accuracy is limited (backtest error {fm['backtest_mape_pct']:.0f}%); treat the forecast as indicative.")
    for a in (f.get("anomalies") or [])[:2]:
        F.append(f"Unusual activity on {a['period']}: {money(a['actual'])} versus about {money(a['expected'])} expected ({a['direction']} normal).")
    if f["period"]["days"] < 14:
        risks.append("Short period: day-to-day noise can dominate the changes.")
    if not R:
        R.append({"title": "Keep monitoring", "priority": "low", "detail": "No threshold was crossed; review the trend and top products weekly."})
    order = {"high": 0, "medium": 1, "low": 2}
    return {"summary": summary, "findings": F[:7], "recommendations": sorted(R, key=lambda x: order[x["priority"]])[:5],
            "risks": risks[:3]}


# ----------------------------------------------------------------------------- Claude
def _client():
    import anthropic
    return anthropic.Anthropic(max_retries=2, timeout=120.0)


def ai_insights(facts: dict) -> dict:
    client = _client()
    response = client.beta.messages.create(
        model=settings.CIQ_AI_MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=SYSTEM,
        messages=[{"role": "user", "content": "Facts (JSON):\n" + json.dumps(facts, ensure_ascii=False)}],
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("refusal: the model declined this request")
    if response.stop_reason == "max_tokens":
        raise ValueError("AI response was cut off.")
    text = "".join(b.text for b in response.content if b.type == "text")
    data = json.loads(text)
    data["model"] = response.model
    return data


def ai_available() -> bool:
    return settings.CIQ_AI != "off"


def generate(facts: dict, use_ai: bool = True) -> dict:
    """Insights for ``facts``. Tries Claude when allowed, otherwise / on failure the rule engine."""
    reason = "AI disabled for this request" if not use_ai else "AI switched off (CIQ_AI=off)"
    if use_ai and ai_available():
        try:
            out = ai_insights(facts)
            out["source"] = "ai"
            return out
        except Exception as e:  # noqa: BLE001 - any failure falls back to the rule engine
            import anthropic
            if isinstance(e, anthropic.AuthenticationError):
                reason = "No valid Anthropic API credentials configured"
            elif isinstance(e, anthropic.RateLimitError):
                reason = "Claude API rate limit reached"
            elif isinstance(e, anthropic.APIConnectionError):
                reason = "Could not reach the Claude API"
            elif isinstance(e, anthropic.APIStatusError):
                reason = f"Claude API error ({e.status_code})"
            elif str(e).startswith("refusal"):
                reason = "The AI model declined the request"
            elif "authentication" in str(e).lower() or "api_key" in str(e).lower():
                reason = "No Anthropic API credentials configured"
            else:
                reason = f"AI unavailable: {type(e).__name__}"
            log.warning("AI insights fell back to rules: %s (%s)", reason, e)
    out = rule_based(facts)
    out["source"] = "rules"
    out["fallback_reason"] = reason
    return out
