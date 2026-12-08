import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from analytics.models import ActivityLog, Dataset, Report

from .conftest import make_csv


def test_login_required(client, db):
    r = client.get("/")
    assert r.status_code == 302 and r.url.startswith("/login/")


@pytest.mark.parametrize("role,upload,users_page", [("viewer", 403, 403), ("analyst", 200, 403), ("admin", 200, 200)])
def test_role_permissions(client_for, dataset, role, upload, users_page):
    c = client_for(role)
    assert c.get("/").status_code == 200
    assert c.get(f"/reports/").status_code == 200
    assert c.get("/datasets/upload/").status_code == upload
    assert c.get("/reports/new/").status_code == upload
    assert c.get("/users/").status_code == users_page
    r = c.post(f"/api/datasets/{dataset.pk}/insights/", data=json.dumps({"preset": "ytd"}), content_type="application/json")
    assert r.status_code == upload


def test_only_admin_can_delete_dataset(client_for, dataset):
    assert client_for("analyst").post(f"/datasets/{dataset.pk}/delete/").status_code == 403
    assert client_for("admin").post(f"/datasets/{dataset.pk}/delete/").status_code == 302
    assert not Dataset.objects.filter(pk=dataset.pk).exists()


def test_overview_api(client_for, dataset):
    c = client_for("viewer")
    d = c.get(f"/api/datasets/{dataset.pk}/overview/?preset=custom&start=2024-01-01&end=2024-01-31").json()
    assert d["grain"] == "day" and len(d["trend"]) == 31 and d["kpis"]["current"]["orders"] > 0
    assert c.get(f"/api/datasets/{dataset.pk}/overview/?preset=custom&start=2024-02-01&end=2024-01-01").status_code == 400
    assert c.get(f"/api/datasets/{dataset.pk}/periods/?grain=decade").status_code == 400
    drill = c.get(f"/api/datasets/{dataset.pk}/drill/?preset=all&category=Books").json()
    assert drill["level"] == "sub_category"


def test_upload_flow_and_validation(client_for, users):
    c = client_for("analyst")
    r = c.post("/datasets/upload/", {"name": "Store A", "file": SimpleUploadedFile("a.csv", make_csv(60), "text/csv")})
    ds = Dataset.objects.get(name="Store A")
    assert r.status_code == 302 and r.url == f"/datasets/{ds.pk}/" and ds.is_ready
    r = c.post("/datasets/upload/", {"name": "store a", "file": SimpleUploadedFile("a.pdf", b"%PDF", "application/pdf")})
    assert r.status_code == 200 and b"already exists" in r.content and b"Upload a .csv or .xlsx" in r.content
    assert ActivityLog.objects.filter(action="dataset.uploaded").exists()
    page = c.get(f"/datasets/{ds.pk}/?q=Elec&sort=sales&dir=desc&size=50")
    assert page.status_code == 200 and b"Validation report" in page.content


def test_report_creation_and_downloads(client_for, dataset):
    c = client_for("analyst")
    r = c.post("/reports/new/", {"dataset": dataset.pk, "period": "custom", "start": "2024-02-01", "end": "2024-01-01", "use_ai": ""})
    assert r.status_code == 200 and b"on or before the end date" in r.content
    r = c.post("/reports/new/", {"dataset": dataset.pk, "period": "weekly", "reference_date": "2024-05-15", "category": "Books"})
    rep = Report.objects.get()
    assert r.status_code == 302 and rep.start.isoformat() == "2024-05-13" and rep.filters == {"category": "Books"}
    v = client_for("viewer")
    for fmt, ctype in (("pdf", "application/pdf"), ("xlsx", "spreadsheetml"), ("csv", "text/csv")):
        d = v.get(f"/reports/{rep.pk}/download.{fmt}")
        assert d.status_code == 200 and ctype in d["Content-Type"]
    assert v.post(f"/reports/{rep.pk}/delete/").status_code == 403


def test_quick_export_and_dataset_download(client_for, dataset):
    c = client_for("viewer")
    assert c.get(f"/export/{dataset.pk}/pdf/?preset=month").content[:5] == b"%PDF-"
    r = c.get(f"/datasets/{dataset.pk}/download.csv")
    lines = b"".join(r.streaming_content).decode("utf-8-sig").splitlines()
    assert lines[0].startswith("Order ID,Order Date") and len(lines) == dataset.row_count + 1


def test_schedule_and_user_management(client_for, dataset, users):
    a = client_for("analyst")
    r = a.post("/automation/", {"name": "Daily", "dataset": dataset.pk, "frequency": "daily", "anchor": "latest", "recipients": "bad-email"})
    assert b"Not valid email addresses" in r.content
    a.post("/automation/", {"name": "Daily", "dataset": dataset.pk, "frequency": "daily", "anchor": "latest", "recipients": "ok@x.com"})
    from analytics.models import ScheduledReport
    s = ScheduledReport.objects.get(name="Daily")
    r = a.post(f"/automation/{s.pk}/run/")
    assert r.status_code == 302 and s.runs.count() == 1
    adm = client_for("admin")
    adm.post("/users/", {"username": "newbie", "email": "n@x.com", "role": "Analyst", "password": "Very$ecure-pass1"})
    from analytics.roles import role_of
    from django.contrib.auth import get_user_model
    u = get_user_model().objects.get(username="newbie")
    assert role_of(u) == "Analyst"
    adm.post(f"/users/{u.pk}/role/", {"role": "Viewer"})
    assert role_of(u) == "Viewer"
    adm.post(f"/users/{users['admin'].pk}/toggle/")      # cannot deactivate yourself
    users["admin"].refresh_from_db()
    assert users["admin"].is_active
