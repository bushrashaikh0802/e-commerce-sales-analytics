"""Report building: period windows and immutable report snapshots."""

from __future__ import annotations

from datetime import date, timedelta

from django.utils import timezone

from ..models import ActivityLog, Report, ScheduledReport
from . import insights as I
from . import metrics as M


def month_end(d: date) -> date:
    nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return nxt - timedelta(days=1)


def period_window(period: str, ref: date) -> tuple[date, date]:
    """Calendar period that contains ``ref``."""
    if period == "daily":
        return ref, ref
    if period == "weekly":
        s = ref - timedelta(days=ref.weekday())
        return s, s + timedelta(days=6)
    if period == "monthly":
        return ref.replace(day=1), month_end(ref)
    if period == "quarterly":
        qm = (ref.month - 1) // 3 * 3 + 1
        s = date(ref.year, qm, 1)
        return s, month_end(date(ref.year, qm + 2, 1))
    raise ValueError(period)


def schedule_window(schedule: ScheduledReport, today: date | None = None) -> tuple[date, date]:
    """Window a scheduled run reports on.

    * ``latest``: the period ending on the dataset's newest order date (useful for historical data).
    * ``today``:  the last *complete* calendar period before today.
    """
    ds = schedule.dataset
    if schedule.anchor == ScheduledReport.Anchor.LATEST and ds.date_max:
        end = ds.date_max
        if schedule.frequency == "daily":
            return end, end
        if schedule.frequency == "weekly":
            return end - timedelta(days=6), end
        return end.replace(day=1), end
    today = today or timezone.localdate()
    if schedule.frequency == "daily":
        d = today - timedelta(days=1)
        return d, d
    if schedule.frequency == "weekly":
        return period_window("weekly", today - timedelta(days=7))
    last = today.replace(day=1) - timedelta(days=1)
    return period_window("monthly", last)


def default_title(dataset, period: str, start: date, end: date) -> str:
    if period == "daily":
        span = start.strftime("%d %b %Y")
    elif period == "monthly" and start.day == 1:
        span = start.strftime("%B %Y")
    elif period == "quarterly":
        span = f"Q{(start.month - 1) // 3 + 1} {start.year}"
    else:
        span = f"{start:%d %b %Y} – {end:%d %b %Y}"
    label = dict(Report.Period.choices).get(period, "Custom")
    return f"{label} report · {span} · {dataset.name}"


def snapshot(dataset, start: date, end: date, filters=None) -> dict:
    qs = M.base_qs(dataset, start, end, filters)
    data = M.overview(dataset, start, end, filters)
    data["dataset"] = {"id": dataset.id, "name": dataset.name, "currency": dataset.currency}
    if dataset.has("product"):
        data["products"] = M.breakdown(qs, "product", 10)
        data["pareto"] = M.pareto_block(qs)
    if (end - start).days >= 60:
        data["periods"] = M.period_table(dataset, "month", filters, start, end)
    if dataset.has("customer"):
        data["rfm"] = M.rfm_block(M.rfm_window(dataset, end, filters))
    if dataset.has("discount"):
        data["discounts"] = M.discount_block(qs)
    data["forecast"] = M.forecast_block(dataset, filters)
    return data


def build_report(dataset, start: date, end: date, *, period: str = "custom", filters=None, use_ai: bool = False,
                 user=None, title: str = "", schedule=None) -> Report:
    filters = {k: v for k, v in (filters or {}).items() if v}
    data = snapshot(dataset, start, end, filters)
    facts = I.build_facts(dataset, start, end, filters)
    ins = I.generate(facts, use_ai=use_ai)
    report = Report.objects.create(
        dataset=dataset, title=title or default_title(dataset, period, start, end), period=period,
        start=start, end=end, filters=filters, data=data, insights=ins, created_by=user, schedule=schedule)
    ActivityLog.log(user, "report.created", report.title,
                    f"{data['kpis']['current']['orders']} orders · insights by {ins['source']}")
    return report
