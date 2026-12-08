"""Views: pages, JSON API and file downloads. Business logic lives in services/."""

from __future__ import annotations

import json
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from django.conf import settings

from .forms import ReportForm, ScheduleForm, UploadForm, UserCreateForm, parse_iso
from .models import ActivityLog, Dataset, Report, SalesRecord, ScheduledReport
from .roles import ROLES, has_role, role_of, role_required, set_role
from .services import exporters, insights, metrics
from .services.automation import run_schedule
from .services.ingest import ingest
from .services.reports import build_report, default_title, period_window, snapshot

PRESETS = [("ytd", "Year to date"), ("last30", "Last 30 days"), ("last90", "Last 90 days"), ("month", "Latest month"),
           ("quarter", "Latest quarter"), ("last12", "Last 12 months"), ("all", "All time"), ("custom", "Custom range")]


# ----------------------------------------------------------------------------- helpers
def current_dataset(request, pk=None) -> Dataset | None:
    qs = Dataset.objects.filter(status=Dataset.Status.READY)
    ds = None
    if pk:
        ds = get_object_or_404(qs, pk=pk)
    elif request.session.get("dataset_id"):
        ds = qs.filter(pk=request.session["dataset_id"]).first()
    ds = ds or qs.first()
    if ds:
        request.session["dataset_id"] = ds.pk
    return ds


def resolve_range(ds: Dataset, p) -> tuple[date, date, str]:
    """Date range from a preset (relative to the newest order date) or custom start/end."""
    preset = p.get("preset") or "ytd"
    ref = ds.date_max
    if preset == "custom":
        s, e = parse_iso(p.get("start"), ds.date_min), parse_iso(p.get("end"), ds.date_max)
        if s > e:
            raise ValueError("The start date must be on or before the end date.")
        return s, e, preset
    if preset == "last30":
        return ref - timedelta(days=29), ref, preset
    if preset == "last90":
        return ref - timedelta(days=89), ref, preset
    if preset == "month":
        return period_window("monthly", ref) + (preset,)
    if preset == "quarter":
        return period_window("quarterly", ref) + (preset,)
    if preset == "last12":
        return ref - timedelta(days=364), ref, preset
    if preset == "all":
        return ds.date_min, ds.date_max, preset
    return date(ref.year, 1, 1), ref, "ytd"


def filters_from(p) -> dict:
    return {f: p.get(f) for f in metrics.FILTER_FIELDS if p.get(f)}


def json_error(msg, status=400):
    return JsonResponse({"error": msg}, status=status)


def _num(o):
    if isinstance(o, (date,)):
        return o.isoformat()
    raise TypeError


def api_json(data):
    return JsonResponse(data, json_dumps_params={"default": _num}, safe=False)


# ----------------------------------------------------------------------------- pages
@login_required
def overview(request):
    ds = current_dataset(request, request.GET.get("dataset"))
    if not ds:
        return render(request, "analytics/empty.html", {"title": "Overview"})
    return render(request, "analytics/overview.html", {
        "ds": ds, "presets": PRESETS,
        "options": metrics.filter_options(ds),
        "ai_on": insights.ai_available(),
    })


@login_required
def explore(request, pk):
    ds = current_dataset(request, pk)
    return render(request, "analytics/explore.html", {"ds": ds})


@login_required
@require_GET
def dashboard_app(request):
    """Serve the existing interactive dashboard (dashboard/dashboard.html) from the project."""
    path = settings.CIQ_DASHBOARD_HTML
    if not path.exists():
        raise Http404("dashboard.html not built; run python python/build_dashboard.py")
    return HttpResponse(path.read_text(encoding="utf-8"), content_type="text/html; charset=utf-8")


# ----------------------------------------------------------------------------- JSON API
@login_required
@require_GET
def api_overview(request, pk):
    ds = current_dataset(request, pk)
    try:
        s, e, preset = resolve_range(ds, request.GET)
    except ValueError as ex:
        return json_error(str(ex))
    data = metrics.overview(ds, s, e, filters_from(request.GET), request.GET.get("grain") or None)
    data["preset"] = preset
    data["data_range"] = [ds.date_min.isoformat(), ds.date_max.isoformat()]
    return api_json(data)


@login_required
@require_GET
def api_periods(request, pk):
    ds = current_dataset(request, pk)
    grain = request.GET.get("grain", "month")
    if grain not in ("month", "quarter", "year"):
        return json_error("grain must be month, quarter or year")
    rows = metrics.period_table(ds, grain, filters_from(request.GET))
    return api_json({"grain": grain, "rows": rows[-24:] if grain == "month" else rows})


@login_required
@require_GET
def api_drill(request, pk):
    ds = current_dataset(request, pk)
    try:
        s, e, _ = resolve_range(ds, request.GET)
    except ValueError as ex:
        return json_error(str(ex))
    f = {k: v for k, v in filters_from(request.GET).items() if k not in metrics.DRILL_LEVELS}
    path = {lv: request.GET.get(lv) for lv in metrics.DRILL_LEVELS if request.GET.get(lv)}
    return api_json(metrics.drill(metrics.base_qs(ds, s, e, f), path))


@login_required
@require_GET
def api_analytics(request, pk):
    """Slower model-based blocks (forecast, RFM, Pareto, discounts), loaded after the page."""
    ds = current_dataset(request, pk)
    try:
        s, e, _ = resolve_range(ds, request.GET)
    except ValueError as ex:
        return json_error(str(ex))
    f = filters_from(request.GET)
    qs = metrics.base_qs(ds, s, e, f)
    return api_json({
        "forecast": metrics.forecast_block(ds, f),
        "rfm": metrics.rfm_block(metrics.rfm_window(ds, e, f)) if ds.has("customer") else None,
        "pareto": metrics.pareto_block(qs) if ds.has("product") else None,
        "discounts": metrics.discount_block(qs) if ds.has("discount") else None,
    })


@role_required("Analyst")
@require_POST
def api_insights(request, pk):
    ds = current_dataset(request, pk)
    try:
        body = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return json_error("Invalid JSON body")
    try:
        s, e, _ = resolve_range(ds, body)
    except ValueError as ex:
        return json_error(str(ex))
    facts = insights.build_facts(ds, s, e, filters_from(body))
    out = insights.generate(facts, use_ai=bool(body.get("use_ai", True)))
    ActivityLog.log(request.user, "insights.generated", ds.name, f"{s} – {e} · {out['source']}")
    return api_json({"insights": out, "range": [s, e]})


@login_required
@require_GET
def quick_export(request, pk, fmt):
    """Download the current Overview selection as PDF / Excel / CSV without saving a report."""
    ds = current_dataset(request, pk)
    try:
        s, e, _ = resolve_range(ds, request.GET)
    except ValueError as ex:
        messages.error(request, str(ex))
        return redirect("overview")
    f = filters_from(request.GET)
    r = Report(dataset=ds, period="custom", start=s, end=e, filters=f, title=default_title(ds, "custom", s, e),
               data=snapshot(ds, s, e, f), insights=insights.generate(insights.build_facts(ds, s, e, f), use_ai=False))
    r.created_at = timezone.now()
    ActivityLog.log(request.user, "export", ds.name, f"{fmt} {s} – {e}")
    return _report_file(r, fmt)


def _report_file(report, fmt):
    stem = f"commerceiq_{report.start:%Y%m%d}_{report.end:%Y%m%d}"
    if fmt == "pdf":
        return HttpResponse(exporters.report_pdf(report), content_type="application/pdf",
                            headers={"Content-Disposition": f'attachment; filename="{stem}.pdf"'})
    if fmt == "xlsx":
        return HttpResponse(exporters.report_xlsx(report),
                            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            headers={"Content-Disposition": f'attachment; filename="{stem}.xlsx"'})
    if fmt == "csv":
        return HttpResponse(exporters.report_csv(report), content_type="text/csv; charset=utf-8",
                            headers={"Content-Disposition": f'attachment; filename="{stem}.csv"'})
    raise Http404


# ----------------------------------------------------------------------------- datasets
@login_required
def dataset_list(request):
    q = request.GET.get("q", "").strip()
    qs = Dataset.objects.select_related("uploaded_by")
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(original_filename__icontains=q))
    return render(request, "analytics/datasets.html", {"datasets": qs, "q": q})


@role_required("Analyst")
def dataset_upload(request):
    form = UploadForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        f = form.cleaned_data["file"]
        data = f.read()
        ds = Dataset.objects.create(name=form.cleaned_data["name"], description=form.cleaned_data["description"],
                                    original_filename=f.name, uploaded_by=request.user)
        f.seek(0)
        ds.source_file.save(f.name, f, save=True)
        overrides = {k: form.cleaned_data[c] for k, c in (("order_date", "date_column"), ("sales", "sales_column"))
                     if form.cleaned_data.get(c)}
        ingest(ds, f.name, data, overrides)
        ActivityLog.log(request.user, "dataset.uploaded", ds.name, f"{ds.status}: {ds.row_count} rows")
        if ds.is_ready:
            request.session["dataset_id"] = ds.pk
            messages.success(request, f"“{ds.name}” imported: {ds.row_count:,} rows ready for analysis.")
        else:
            messages.error(request, f"“{ds.name}” could not be imported. {ds.error}")
        return redirect("dataset_detail", pk=ds.pk)
    return render(request, "analytics/upload.html", {"form": form})


SORTABLE = ["order_id", "order_date", "customer", "product", "category", "region", "quantity", "discount", "sales", "profit"]


@login_required
def dataset_detail(request, pk):
    ds = get_object_or_404(Dataset, pk=pk)
    ctx = {"ds": ds}
    if ds.is_ready:
        qs = ds.records.all()
        q = request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(order_id__icontains=q) | Q(customer__icontains=q) | Q(product__icontains=q) |
                           Q(category__icontains=q) | Q(region__icontains=q))
        sort = request.GET.get("sort", "order_date")
        desc = request.GET.get("dir", "desc") == "desc"
        if sort not in SORTABLE:
            sort = "order_date"
        qs = qs.order_by(("-" if desc else "") + sort, "id")
        size = int(request.GET.get("size", 25)) if request.GET.get("size", "25").isdigit() else 25
        size = size if size in (25, 50, 100) else 25
        page = Paginator(qs, size).get_page(request.GET.get("page"))
        issues = ds.validation.get("issues", [])
        from .services.ingest import FIELD_LABELS
        ctx.update({"mapping": [(FIELD_LABELS.get(k, k), v) for k, v in ds.column_map.items()],
                    "page": page, "q": q, "sort": sort, "dir": "desc" if desc else "asc", "size": size,
                    "issues": issues, "columns": [(c, FIELD_LABELS.get(c, c)) for c in SORTABLE],
                    "n_warn": sum(1 for i in issues if i["level"] == "warning"),
                    "stats": ds.records.aggregate(customers=Count("customer", distinct=True),
                                                  products=Count("product", distinct=True))})
    return render(request, "analytics/dataset_detail.html", ctx)


@login_required
@require_GET
def dataset_download(request, pk, fmt):
    ds = get_object_or_404(Dataset, pk=pk, status=Dataset.Status.READY)
    qs = ds.records.order_by("order_date", "id")
    if fmt == "xlsx":
        return HttpResponse(exporters.records_xlsx(qs), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            headers={"Content-Disposition": f'attachment; filename="{ds.name[:40]}_clean.xlsx"'})
    cols = ["order_id", "order_date", "customer", "product", "category", "sub_category", "region", "city",
            "payment_method", "shipping_mode", "quantity", "discount", "sales", "profit"]
    heads = ["Order ID", "Order Date", "Customer ID", "Product Name", "Category", "Sub-Category", "State", "City",
             "Payment Method", "Shipping Mode", "Quantity", "Discount", "Sales", "Profit"]

    def esc(v):
        s = "" if v is None else str(v)
        return '"' + s.replace('"', '""') + '"' if any(c in s for c in ',"\n') else s

    def rows():
        yield "﻿" + ",".join(heads) + "\n"
        for r in qs.values_list(*cols).iterator(chunk_size=5000):
            yield ",".join(esc(v) for v in r) + "\n"
    return StreamingHttpResponse(rows(), content_type="text/csv; charset=utf-8",
                                 headers={"Content-Disposition": f'attachment; filename="{ds.name[:40]}_clean.csv"'})


@login_required
@require_POST
def dataset_activate(request, pk):
    ds = get_object_or_404(Dataset, pk=pk, status=Dataset.Status.READY)
    request.session["dataset_id"] = ds.pk
    nxt = request.POST.get("next") or reverse("overview")
    return redirect(nxt if nxt.startswith("/") else reverse("overview"))


@role_required("Admin")
@require_POST
def dataset_delete(request, pk):
    ds = get_object_or_404(Dataset, pk=pk)
    name = ds.name
    if ds.source_file:
        ds.source_file.delete(save=False)
    ds.delete()
    ActivityLog.log(request.user, "dataset.deleted", name)
    messages.success(request, f"Dataset “{name}” and its reports were deleted.")
    return redirect("dataset_list")


# ----------------------------------------------------------------------------- reports
@login_required
def report_list(request):
    qs = Report.objects.select_related("dataset", "created_by")
    q, period = request.GET.get("q", "").strip(), request.GET.get("period", "")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(dataset__name__icontains=q))
    if period in dict(Report.Period.choices):
        qs = qs.filter(period=period)
    page = Paginator(qs, 15).get_page(request.GET.get("page"))
    return render(request, "analytics/reports.html", {"page": page, "q": q, "period": period,
                                                      "periods": Report.Period.choices})


@role_required("Analyst")
def report_new(request):
    ds = current_dataset(request)
    initial = {"dataset": ds, "reference_date": ds.date_max if ds else None, "use_ai": insights.ai_available()}
    for k in ("period", "start", "end", "category", "region"):
        if request.GET.get(k):
            initial[k] = request.GET[k]
    form = ReportForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        c = form.cleaned_data
        if c["period"] == "custom":
            s, e = c["start"], c["end"]
        else:
            s, e = period_window(c["period"], c["reference_date"])
        r = build_report(c["dataset"], s, e, period=c["period"], use_ai=c["use_ai"], user=request.user,
                         title=c["title"], filters={"category": c["category"], "region": c["region"]})
        if c["use_ai"] and r.insights.get("source") != "ai":
            messages.warning(request, f"AI insights unavailable ({r.insights.get('fallback_reason')}); the rule engine wrote the insights.")
        messages.success(request, "Report created.")
        return redirect("report_detail", pk=r.pk)
    return render(request, "analytics/report_new.html", {
        "form": form, "options": metrics.filter_options(ds) if ds else {},
        "ranges": {d.pk: [d.date_min.isoformat(), d.date_max.isoformat()] for d in Dataset.objects.filter(status="ready")}})


@login_required
def report_detail(request, pk):
    r = get_object_or_404(Report.objects.select_related("dataset", "created_by"), pk=pk)
    return render(request, "analytics/report_detail.html", {"r": r, "data_json": r.data})


@login_required
@require_GET
def report_download(request, pk, fmt):
    r = get_object_or_404(Report, pk=pk)
    ActivityLog.log(request.user, "report.downloaded", r.title, fmt)
    return _report_file(r, fmt)


@role_required("Analyst")
@require_POST
def report_delete(request, pk):
    r = get_object_or_404(Report, pk=pk)
    if r.created_by_id != request.user.id and not has_role(request.user, "Admin"):
        messages.error(request, "Only the author or an admin can delete this report.")
        return redirect("report_detail", pk=pk)
    ActivityLog.log(request.user, "report.deleted", r.title)
    r.delete()
    messages.success(request, "Report deleted.")
    return redirect("report_list")


# ----------------------------------------------------------------------------- automation
@login_required
def automation(request):
    form = ScheduleForm(request.POST or None, initial={"dataset": current_dataset(request)})
    if request.method == "POST":
        if not has_role(request.user, "Analyst"):
            messages.error(request, "Creating schedules needs the Analyst role.")
            return redirect("automation")
        if form.is_valid():
            s = form.save(commit=False)
            s.created_by = request.user
            s.next_run_at = s.compute_next_run(timezone.now())
            s.save()
            ActivityLog.log(request.user, "schedule.created", s.name, s.get_frequency_display())
            messages.success(request, f"Schedule “{s.name}” created. First run: {timezone.localtime(s.next_run_at):%d %b %Y %H:%M}.")
            return redirect("automation")
    return render(request, "analytics/automation.html", {
        "form": form, "schedules": ScheduledReport.objects.select_related("dataset").annotate(n_runs=Count("runs")),
        "activity": ActivityLog.objects.select_related("user")[:25]})


@role_required("Analyst")
@require_POST
def schedule_action(request, pk, action):
    s = get_object_or_404(ScheduledReport, pk=pk)
    if action == "run":
        r = run_schedule(s, user=request.user)
        messages.success(request, f"Ran “{s.name}”: report created" + (f" and emailed to {len(s.recipient_list)} recipient(s)." if s.recipient_list else "."))
        return redirect("report_detail", pk=r.pk)
    if action == "toggle":
        s.is_active = not s.is_active
        s.save(update_fields=["is_active"])
        ActivityLog.log(request.user, "schedule.paused" if not s.is_active else "schedule.resumed", s.name)
        messages.success(request, f"“{s.name}” {'resumed' if s.is_active else 'paused'}.")
    elif action == "delete":
        ActivityLog.log(request.user, "schedule.deleted", s.name)
        s.delete()
        messages.success(request, "Schedule deleted.")
    else:
        raise Http404
    return redirect("automation")


# ----------------------------------------------------------------------------- users
@role_required("Admin")
def users(request):
    User = get_user_model()
    form = UserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        c = form.cleaned_data
        u = User.objects.create_user(c["username"], c["email"], c["password"])
        set_role(u, c["role"])
        ActivityLog.log(request.user, "user.created", u.username, c["role"])
        messages.success(request, f"User “{u.username}” created as {c['role']}.")
        return redirect("users")
    people = [(u, role_of(u)) for u in User.objects.prefetch_related("groups").order_by("username")]
    return render(request, "analytics/users.html", {"form": form, "people": people, "roles": ROLES})


@role_required("Admin")
@require_POST
def user_action(request, pk, action):
    u = get_object_or_404(get_user_model(), pk=pk)
    if u == request.user:
        messages.error(request, "You can't change your own role or deactivate yourself.")
        return redirect("users")
    if action == "role" and request.POST.get("role") in ROLES:
        set_role(u, request.POST["role"])
        u.is_superuser = False
        u.save(update_fields=["is_superuser"])
        ActivityLog.log(request.user, "user.role", u.username, request.POST["role"])
        messages.success(request, f"{u.username} is now {request.POST['role']}.")
    elif action == "toggle":
        u.is_active = not u.is_active
        u.save(update_fields=["is_active"])
        ActivityLog.log(request.user, "user.activated" if u.is_active else "user.deactivated", u.username)
        messages.success(request, f"{u.username} {'activated' if u.is_active else 'deactivated'}.")
    return redirect("users")


# ----------------------------------------------------------------------------- errors
def error_403(request, exception=None):
    return render(request, "analytics/error.html", {"code": 403, "title": "Access denied",
                                                    "message": str(exception) if exception else "You don't have permission to do that."}, status=403)


def error_404(request, exception=None):
    return render(request, "analytics/error.html", {"code": 404, "title": "Page not found",
                                                    "message": "The page or record you asked for doesn't exist."}, status=404)
