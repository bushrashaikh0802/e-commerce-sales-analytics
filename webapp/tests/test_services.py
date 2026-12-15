import io
import json
from datetime import date
from types import SimpleNamespace

import pandas as pd
import pytest
from openpyxl import Workbook

from analytics.models import Dataset, ScheduledReport
from analytics.services import exporters, insights, metrics
from analytics.services.automation import run_due
from analytics.services.ingest import (IngestError, currency_from_country, map_columns, parse_dates, read_table,
                                       to_number, validate_and_clean)
from analytics.services.reports import build_report, period_window

from .conftest import make_csv


# ----------------------------------------------------------------------------- ingestion
def test_column_mapping_synonyms():
    m = map_columns(["Invoice No", "Purchase Date", "Revenue (INR)", "Units Sold", "Country", "Client"])
    assert m == {"order_id": "Invoice No", "order_date": "Purchase Date", "sales": "Revenue (INR)",
                 "quantity": "Units Sold", "region": "Country", "customer": "Client"}


def test_currency_from_country_column():
    assert currency_from_country(pd.DataFrame({"Country": ["India"] * 9 + ["Nepal"]})) == "₹"
    assert currency_from_country(pd.DataFrame({"country": ["United States", " USA "]})) is None   # no 80% majority
    assert currency_from_country(pd.DataFrame({"Country": ["India", "Nepal"]})) is None
    assert currency_from_country(pd.DataFrame({"Region": ["India"]})) is None


def test_number_and_date_parsing():
    assert to_number(pd.Series(["₹1,200.50", "$3,000", "(250)", "Rs. 99", "N/A"])).tolist()[:4] == [1200.5, 3000, -250, 99]
    assert pd.isna(to_number(pd.Series(["N/A"]))[0])
    d = parse_dates(pd.Series(["15/03/2024", "02/04/2024", "bad"]))
    assert d[0] == pd.Timestamp(2024, 3, 15) and d[1] == pd.Timestamp(2024, 4, 2) and pd.isna(d[2])


def test_validation_detects_and_fixes_problems():
    raw = ("Purchase Date,Revenue,Product,Region,Units Sold,Discount\n"
           '15/03/2024,"₹1,200.50",Widget,North,2,10\n16/03/2024,₹800,Gadget,South,1,0\n16/03/2024,₹800,Gadget,South,1,0\n'
           "not a date,₹50,Widget,North,1,0\n17/03/2024,N/A,Widget,East,1,5\n18/03/2024,₹2400,Gizmo,,3,20\n19/03/2024,₹300,Gizmo,West,-1,0\n")
    clean, rep = validate_and_clean(read_table("m.csv", raw.encode()))
    codes = {i["code"] for i in rep["issues"]}
    assert {"duplicates", "invalid_dates", "invalid_sales", "non_positive_quantity", "missing_values", "discount_scaled"} <= codes
    assert rep["rows_loaded"] == 3 and rep["duplicates_removed"] == 1 and rep["currency"] == "₹"
    assert round(clean["sales"].sum(), 2) == 4400.5
    assert clean["discount"].max() == pytest.approx(0.2)
    assert (clean["region"] == "Unknown").sum() == 1


def test_missing_required_columns_is_rejected():
    with pytest.raises(IngestError, match="order date, sales amount"):
        validate_and_clean(read_table("x.csv", b"foo,bar\n1,2\n"))


def test_excel_upload_with_quantity_times_price(db, users):
    wb = Workbook()
    ws = wb.active
    ws.append(["Invoice Date", "Qty", "Unit Price", "Category"])
    ws.append([date(2024, 1, 5), 2, 10.0, "Toys"])
    ws.append([date(2024, 1, 6), 1, 5.5, "Books"])
    buf = io.BytesIO()
    wb.save(buf)
    clean, rep = validate_and_clean(read_table("s.xlsx", buf.getvalue()))
    assert clean["sales"].tolist() == [20.0, 5.5]
    assert "sales_computed" in {i["code"] for i in rep["issues"]}


def test_ingest_loads_records(dataset):
    assert dataset.status == Dataset.Status.READY
    df = pd.read_csv(io.BytesIO(make_csv()))
    assert dataset.row_count == len(df)
    assert {"profit", "category", "region", "customer", "discount"} <= set(dataset.capabilities)


# ----------------------------------------------------------------------------- metrics (ORM) vs pandas
def test_kpis_match_pandas(dataset):
    df = pd.read_csv(io.BytesIO(make_csv()), parse_dates=["Order Date"])
    s, e = date(2024, 1, 1), date(2024, 6, 30)
    k = metrics.kpis(metrics.base_qs(dataset, s, e, {"category": "Electronics"}))
    m = df[(df["Order Date"] >= "2024-01-01") & (df["Order Date"] <= "2024-06-30") & (df.Category == "Electronics")]
    assert k["sales"] == pytest.approx(m.Sales.sum())
    assert k["orders"] == m["Order ID"].nunique()
    assert k["customers"] == m["Customer ID"].nunique()
    assert k["margin"] == pytest.approx(m.Profit.sum() / m.Sales.sum() * 100)


def test_compare_previous_and_last_year(dataset):
    c = metrics.compare(dataset, date(2024, 3, 1), date(2024, 3, 31))
    assert c["previous_range"] == ["2024-01-30", "2024-02-29"]
    assert c["last_year_range"] == ["2023-03-01", "2023-03-31"]
    prev = metrics.kpis(metrics.base_qs(dataset, date(2024, 1, 30), date(2024, 2, 29)))
    assert c["change_prev"]["sales"] == pytest.approx((c["current"]["sales"] - prev["sales"]) / prev["sales"] * 100)


def test_period_table_and_grains(dataset):
    q = metrics.period_table(dataset, "quarter")
    assert q[0]["label"] == "Q1 2023" and q[0]["change_prev"] is None
    assert q[4]["change_yoy"] is not None                 # Q1 2024 vs Q1 2023
    assert metrics.auto_grain(date(2024, 1, 1), date(2024, 1, 31)) == "day"
    assert metrics.auto_grain(date(2024, 1, 1), date(2024, 12, 31)) == "month"
    days = metrics.fill_days(metrics.trend(metrics.base_qs(dataset, date(2024, 1, 1), date(2024, 1, 10)), "day"),
                             date(2024, 1, 1), date(2024, 1, 10))
    assert len(days) == 10


def test_partial_weeks_are_not_scored_as_anomalies():
    s = [{"period": "2024-12-23", "label": "a", "sales": 100}, {"period": "2024-12-30", "label": "b", "sales": 5}]
    assert [r["period"] for r in metrics.complete_periods(s, "week", date(2024, 12, 23), date(2024, 12, 31), date(2024, 12, 30))] == ["2024-12-23"]
    s2 = [{"period": "2024-01-01", "label": "x", "sales": 1}, {"period": "2024-01-08", "label": "y", "sales": 1}]
    assert len(metrics.complete_periods(s2, "week", date(2024, 1, 3), date(2024, 1, 14))) == 1   # partial first week dropped
    assert metrics.complete_periods(s2, "day", date(2024, 1, 3), date(2024, 1, 14)) == s2


def test_drill_down_levels(dataset):
    qs = metrics.base_qs(dataset)
    assert metrics.drill(qs, {})["level"] == "category"
    d = metrics.drill(qs, {"category": "Electronics"})
    assert d["level"] == "sub_category" and d["can_drill"]
    p = metrics.drill(qs, {"category": "Electronics", "sub_category": "Electronics-sub"})
    assert p["level"] == "product" and not p["can_drill"] and all(r["name"].startswith("Elec") for r in p["rows"])


def test_models_blocks(dataset):
    fc = metrics.forecast_block(dataset)
    assert fc["seasonal"] and len(fc["forecast"]) == 6 and fc["mape"] is not None
    r = metrics.rfm_block(metrics.rfm_window(dataset, date(2025, 3, 10)))
    assert sum(s["customers"] for s in r["segments"]) == r["customers"]
    p = metrics.pareto_block(metrics.base_qs(dataset))
    assert p["a_revenue"] + p["b_revenue"] + p["c_revenue"] == pytest.approx(metrics.kpis(metrics.base_qs(dataset))["sales"])


# ----------------------------------------------------------------------------- insights
def test_rule_engine_insights(dataset):
    f = insights.build_facts(dataset, date(2024, 1, 1), date(2024, 12, 31))
    out = insights.generate(f, use_ai=True)          # CIQ_AI=off in tests → rules
    assert out["source"] == "rules" and out["summary"] and out["findings"] and out["recommendations"]
    assert all(r["priority"] in ("high", "medium", "low") for r in out["recommendations"])
    assert isinstance(f["kpis"]["orders"], int)


def test_ai_insights_parses_claude_response(dataset, settings, monkeypatch):
    """The Claude call is mocked: verifies the request shape and the JSON parsing."""
    settings.CIQ_AI = "auto"
    payload = {"summary": "Sales grew.", "findings": ["A"], "recommendations": [{"title": "T", "detail": "D", "priority": "high"}], "risks": []}
    seen = {}

    class FakeMessages:
        def create(self, **kw):
            seen.update(kw)
            return SimpleNamespace(stop_reason="end_turn", model=kw["model"], content=[SimpleNamespace(type="text", text=json.dumps(payload))])

    monkeypatch.setattr(insights, "_client", lambda: SimpleNamespace(beta=SimpleNamespace(messages=FakeMessages())))
    out = insights.generate({"x": 1}, use_ai=True)
    assert out["source"] == "ai" and out["summary"] == "Sales grew." and out["model"] == "claude-opus-5-5"
    assert seen["output_config"]["format"]["type"] == "json_schema" and seen["fallbacks"] == "default"
    assert "Use ONLY numbers" in seen["system"]


def test_ai_failure_falls_back_to_rules(dataset, settings, monkeypatch):
    settings.CIQ_AI = "auto"

    def boom():
        raise RuntimeError("network down")
    monkeypatch.setattr(insights, "_client", boom)
    f = insights.build_facts(dataset, date(2024, 1, 1), date(2024, 3, 31))
    out = insights.generate(f, use_ai=True)
    assert out["source"] == "rules" and "AI unavailable" in out["fallback_reason"]


# ----------------------------------------------------------------------------- reports, exports, automation
def test_period_windows():
    assert period_window("weekly", date(2024, 3, 14)) == (date(2024, 3, 11), date(2024, 3, 17))
    assert period_window("monthly", date(2024, 2, 10)) == (date(2024, 2, 1), date(2024, 2, 29))
    assert period_window("quarterly", date(2024, 11, 3)) == (date(2024, 10, 1), date(2024, 12, 31))


def test_report_and_exports(dataset, users):
    r = build_report(dataset, *period_window("monthly", date(2024, 11, 5)), period="monthly", user=users["analyst"])
    assert r.title.startswith("Monthly report · November 2024")
    assert r.data["kpis"]["current"]["orders"] > 0 and r.insights["source"] == "rules"
    assert exporters.report_pdf(r)[:5] == b"%PDF-"
    assert exporters.report_xlsx(r)[:2] == b"PK"
    assert b"Total sales" in exporters.report_csv(r)


def test_scheduled_report_runs_and_emails(dataset, users, settings, mailoutbox=None):
    from django.core import mail
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    from django.utils import timezone
    s = ScheduledReport.objects.create(name="Weekly", dataset=dataset, frequency="weekly", anchor="latest",
                                       recipients="a@x.com, b@x.com", next_run_at=timezone.now())
    results = run_due()
    assert [x[0] for x in results] == ["ok"]
    s.refresh_from_db()
    assert s.last_run_at and s.next_run_at > timezone.now() and s.runs.count() == 1
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["a@x.com", "b@x.com"]
    assert mail.outbox[0].attachments[0][2] == "application/pdf"
    assert run_due() == []                                 # not due again
