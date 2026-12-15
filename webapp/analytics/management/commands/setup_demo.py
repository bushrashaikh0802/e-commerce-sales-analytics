"""Create roles, demo users and load the project's sample dataset.

    python webapp/manage.py setup_demo                 # users: admin / analyst / viewer
    python webapp/manage.py setup_demo --password "MyS3cret!pass"
"""

import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.utils import timezone

from analytics.models import Dataset, ScheduledReport
from analytics.roles import ROLES, set_role
from analytics.services.ingest import ingest


class Command(BaseCommand):
    help = "Create the Admin / Analyst / Viewer roles, demo users and the sample dataset."

    def add_arguments(self, parser):
        parser.add_argument("--password", help="password for all demo users (default: random, printed once)")
        parser.add_argument("--skip-data", action="store_true")

    def handle(self, *args, **o):
        for r in ROLES:
            Group.objects.get_or_create(name=r)
        User = get_user_model()
        pw = o.get("password") or secrets.token_urlsafe(10)
        created = []
        for username, role in (("admin", "Admin"), ("analyst", "Analyst"), ("viewer", "Viewer")):
            u, new = User.objects.get_or_create(username=username, defaults={
                "email": f"{username}@example.com", "first_name": role})
            if new or o.get("password"):
                u.set_password(pw)
                u.is_superuser = role == "Admin"
                u.save()
                created.append(username)
            set_role(u, role)
        if created:
            self.stdout.write(self.style.SUCCESS(f"Users {', '.join(created)} — password: {pw}"))
        else:
            self.stdout.write("Demo users already exist (pass --password to reset them).")

        if o.get("skip_data") or Dataset.objects.filter(name="Sample e-commerce sales").exists():
            return
        path = settings.CIQ_SAMPLE_CSV
        if not path.exists():
            self.stdout.write(self.style.WARNING(f"Sample data not found at {path}; skipping."))
            return
        admin = User.objects.get(username="admin")
        ds = Dataset.objects.create(name="Sample e-commerce sales", original_filename=path.name, uploaded_by=admin,
                                    description="49,960 cleaned orders from a fictional Indian online store, 2022–2024 (project sample data)")
        self.stdout.write("Loading sample dataset…")
        ingest(ds, path.name, path.read_bytes())
        self.stdout.write(self.style.SUCCESS(f"Dataset ready: {ds.row_count:,} rows, {ds.date_min} – {ds.date_max}"))
        ScheduledReport.objects.get_or_create(
            name="Weekly sales summary", dataset=ds,
            defaults={"frequency": "weekly", "anchor": "latest", "recipients": "sales-team@example.com",
                      "created_by": admin, "next_run_at": timezone.now()})
