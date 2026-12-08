"""Scheduled report runs: build the report, email the PDF, log the outcome."""

from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import EmailMessage
from django.utils import timezone

from ..models import ActivityLog, ScheduledReport
from . import exporters
from .reports import build_report, schedule_window

log = logging.getLogger("analytics")


def email_report(report, recipients: list[str]) -> int:
    if not recipients:
        return 0
    ins, k = report.insights, report.data["kpis"]["current"]
    sym = report.data["dataset"]["currency"]
    body = [report.title, "", ins.get("summary", ""), "", "Key findings:"]
    body += [f"  - {f}" for f in ins.get("findings", [])]
    body += ["", "Recommendations:"]
    body += [f"  [{r['priority'].upper()}] {r['title']}: {r['detail']}" for r in ins.get("recommendations", [])]
    body += ["", f"Sales {sym}{k['sales']:,.0f} · Orders {k['orders']:,}", "", "The full report is attached as a PDF.",
             "— CommerceIQ automated reporting"]
    msg = EmailMessage(subject=f"[CommerceIQ] {report.title}", body="\n".join(body),
                       from_email=settings.DEFAULT_FROM_EMAIL, to=recipients)
    msg.attach(f"report_{report.start:%Y%m%d}_{report.end:%Y%m%d}.pdf", exporters.report_pdf(report), "application/pdf")
    return msg.send(fail_silently=False)


def run_schedule(schedule: ScheduledReport, user=None, now=None):
    now = now or timezone.now()
    start, end = schedule_window(schedule)
    report = build_report(schedule.dataset, start, end, period=schedule.frequency, use_ai=schedule.use_ai,
                          user=user or schedule.created_by, schedule=schedule,
                          title=f"{schedule.name} · {start:%d %b %Y}" + (f" – {end:%d %b %Y}" if end != start else ""))
    sent = 0
    if schedule.recipient_list:
        sent = email_report(report, schedule.recipient_list)
    schedule.last_run_at = now
    schedule.next_run_at = schedule.compute_next_run(now)
    schedule.save(update_fields=["last_run_at", "next_run_at"])
    ActivityLog.log(user, "schedule.run", schedule.name,
                    f"report #{report.pk}; emailed to {len(schedule.recipient_list)} recipient(s)" if sent else f"report #{report.pk}")
    return report


def run_due(now=None) -> list:
    """Run every active schedule whose ``next_run_at`` has passed. Failures are logged, not raised."""
    now = now or timezone.now()
    results = []
    for s in ScheduledReport.objects.filter(is_active=True, next_run_at__lte=now).select_related("dataset"):
        try:
            results.append(("ok", s, run_schedule(s, now=now)))
        except Exception as e:  # noqa: BLE001
            log.exception("Scheduled report %s failed", s.pk)
            ActivityLog.log(None, "schedule.failed", s.name, str(e))
            results.append(("error", s, e))
    return results
