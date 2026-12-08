"""Data model: uploaded datasets, their sales records, generated reports,
report schedules and an audit trail."""

from datetime import date, timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class Dataset(models.Model):
    class Status(models.TextChoices):
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    name = models.CharField(max_length=120)
    description = models.CharField(max_length=300, blank=True)
    source_file = models.FileField(upload_to="uploads/%Y/%m/", blank=True)
    original_filename = models.CharField(max_length=255, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="datasets")
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PROCESSING)
    error = models.TextField(blank=True)

    # results of validation / cleaning
    rows_received = models.PositiveIntegerField(default=0)
    row_count = models.PositiveIntegerField(default=0)
    rows_dropped = models.PositiveIntegerField(default=0)
    duplicates_removed = models.PositiveIntegerField(default=0)
    column_map = models.JSONField(default=dict, blank=True)      # field -> original header
    validation = models.JSONField(default=dict, blank=True)      # issues + stats
    capabilities = models.JSONField(default=list, blank=True)    # optional fields present
    date_min = models.DateField(null=True, blank=True)
    date_max = models.DateField(null=True, blank=True)
    currency = models.CharField(max_length=4, default="$")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

    def has(self, field: str) -> bool:
        return field in (self.capabilities or [])

    @property
    def caps(self) -> dict:
        """Template-friendly capabilities: ``{% if ds.caps.profit %}``."""
        return {c: True for c in self.capabilities or []}

    @property
    def is_ready(self):
        return self.status == self.Status.READY


class SalesRecord(models.Model):
    """One order line. Optional dimensions default to "Unknown" when a file lacks them."""
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="records")
    order_id = models.CharField(max_length=64)
    order_date = models.DateField()
    customer = models.CharField(max_length=120, default="Unknown")
    product = models.CharField(max_length=160, default="Unknown")
    category = models.CharField(max_length=80, default="Unknown")
    sub_category = models.CharField(max_length=80, default="Unknown")
    region = models.CharField(max_length=80, default="Unknown")
    city = models.CharField(max_length=80, default="Unknown")
    payment_method = models.CharField(max_length=40, default="Unknown")
    shipping_mode = models.CharField(max_length=40, default="Unknown")
    quantity = models.FloatField(default=1)
    discount = models.FloatField(default=0)        # fraction 0-1
    sales = models.FloatField()
    profit = models.FloatField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["dataset", "order_date"]),
            models.Index(fields=["dataset", "category", "order_date"]),
            models.Index(fields=["dataset", "region", "order_date"]),
            models.Index(fields=["dataset", "product"]),
            models.Index(fields=["dataset", "customer"]),
        ]


class Report(models.Model):
    class Period(models.TextChoices):
        DAILY = "daily", "Daily"
        WEEKLY = "weekly", "Weekly"
        MONTHLY = "monthly", "Monthly"
        QUARTERLY = "quarterly", "Quarterly"
        CUSTOM = "custom", "Custom range"

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="reports")
    title = models.CharField(max_length=200)
    period = models.CharField(max_length=10, choices=Period.choices)
    start = models.DateField()
    end = models.DateField()
    filters = models.JSONField(default=dict, blank=True)
    data = models.JSONField(default=dict)            # snapshot of every number in the report
    insights = models.JSONField(default=dict)        # summary, findings, recommendations, source
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="reports")
    schedule = models.ForeignKey("ScheduledReport", null=True, blank=True,
                                 on_delete=models.SET_NULL, related_name="runs")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class ScheduledReport(models.Model):
    """Workflow automation: generate (and optionally email) a report on a schedule."""

    class Frequency(models.TextChoices):
        DAILY = "daily", "Daily"
        WEEKLY = "weekly", "Weekly (Mondays)"
        MONTHLY = "monthly", "Monthly (1st)"

    class Anchor(models.TextChoices):
        TODAY = "today", "Calendar (report on the last complete period)"
        LATEST = "latest", "Latest data (period ending on the newest order date)"

    name = models.CharField(max_length=120)
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="schedules")
    frequency = models.CharField(max_length=8, choices=Frequency.choices)
    anchor = models.CharField(max_length=8, choices=Anchor.choices, default=Anchor.LATEST)
    recipients = models.TextField(blank=True, help_text="Comma-separated email addresses")
    use_ai = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    next_run_at = models.DateTimeField(default=timezone.now)
    last_run_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                   on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def recipient_list(self):
        return [e.strip() for e in self.recipients.replace(";", ",").split(",") if e.strip()]

    def compute_next_run(self, after):
        """Next run time strictly after ``after`` (06:00 local time)."""
        local = timezone.localtime(after)
        d = local.date()
        if self.frequency == self.Frequency.DAILY:
            d = d + timedelta(days=1)
        elif self.frequency == self.Frequency.WEEKLY:
            d = d + timedelta(days=7 - d.weekday())
        else:
            d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        return timezone.make_aware(timezone.datetime(d.year, d.month, d.day, 6, 0))


class ActivityLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=40)
    target = models.CharField(max_length=200, blank=True)
    details = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @classmethod
    def log(cls, user, action, target="", details=""):
        return cls.objects.create(user=user if getattr(user, "is_authenticated", False) else None,
                                  action=action, target=str(target)[:200], details=str(details)[:500])
