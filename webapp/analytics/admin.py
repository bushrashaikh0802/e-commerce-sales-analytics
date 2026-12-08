from django.contrib import admin

from .models import ActivityLog, Dataset, Report, SalesRecord, ScheduledReport


@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    list_display = ("name", "status", "row_count", "date_min", "date_max", "uploaded_by", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "original_filename")
    readonly_fields = ("validation", "column_map", "capabilities")


@admin.register(SalesRecord)
class SalesRecordAdmin(admin.ModelAdmin):
    list_display = ("order_id", "order_date", "product", "category", "region", "sales", "profit", "dataset")
    list_filter = ("dataset", "category")
    search_fields = ("order_id", "product", "customer")
    list_select_related = ("dataset",)


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("title", "period", "start", "end", "dataset", "created_by", "created_at")
    list_filter = ("period", "dataset")


@admin.register(ScheduledReport)
class ScheduledReportAdmin(admin.ModelAdmin):
    list_display = ("name", "dataset", "frequency", "is_active", "next_run_at", "last_run_at")


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "action", "target", "details")
    list_filter = ("action",)
