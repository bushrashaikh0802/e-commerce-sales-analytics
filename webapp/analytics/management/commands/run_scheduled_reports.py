"""Run due scheduled reports. Meant for cron / Windows Task Scheduler, e.g. hourly:

    python webapp/manage.py run_scheduled_reports
"""

from django.core.management.base import BaseCommand

from analytics.models import ScheduledReport
from analytics.services.automation import run_due, run_schedule


class Command(BaseCommand):
    help = "Generate (and email) every scheduled report that is due."

    def add_arguments(self, parser):
        parser.add_argument("--schedule", type=int, help="run this schedule id now, even if not due")

    def handle(self, *args, **opts):
        if opts.get("schedule"):
            s = ScheduledReport.objects.get(pk=opts["schedule"])
            r = run_schedule(s)
            self.stdout.write(self.style.SUCCESS(f"Ran '{s.name}': report #{r.pk} {r.title}"))
            return
        results = run_due()
        if not results:
            self.stdout.write("No schedules are due.")
        for status, s, out in results:
            if status == "ok":
                self.stdout.write(self.style.SUCCESS(f"✓ {s.name}: report #{out.pk}"))
            else:
                self.stdout.write(self.style.ERROR(f"✗ {s.name}: {out}"))
