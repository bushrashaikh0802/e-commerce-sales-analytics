import os
from datetime import date, timedelta

import numpy as np
import pytest

os.environ["CIQ_AI"] = "off"   # tests never call the paid API unless a test mocks it


def make_csv(days=800, seed=1) -> bytes:
    """Synthetic order lines: 2 categories, 3 regions, weekly + yearly seasonality."""
    rng = np.random.default_rng(seed)
    start = date(2023, 1, 1)
    lines = ["Order ID,Order Date,Customer ID,Product Name,Category,Sub-Category,State,Payment Method,Quantity,Discount,Sales,Profit"]
    oid = 0
    for d in range(days):
        day = start + timedelta(days=d)
        n = 3 + (2 if day.month in (11, 12) else 0)
        for _ in range(n):
            oid += 1
            cat = ["Electronics", "Books"][oid % 2]
            prod = f"{cat[:4]}-{oid % 5}"
            sales = round(float(rng.uniform(20, 200)) * (3 if cat == "Electronics" else 1), 2)
            disc = [0, 0.1, 0.2, 0.35][oid % 4]
            lines.append(f"O{oid},{day.isoformat()},C{oid % 40},{prod},{cat},{cat}-sub,{['North', 'South', 'West'][oid % 3]},"
                         f"{['Card', 'UPI'][oid % 2]},{1 + oid % 3},{disc},{sales},{round(sales * (0.3 - disc), 2)}")
    return ("\n".join(lines) + "\n").encode()


@pytest.fixture(autouse=True)
def _no_real_ai(settings, monkeypatch):
    """Belt and braces: no test reaches the Claude API (tests that need it mock ``_client``)."""
    settings.CIQ_AI = "off"
    from analytics.services import insights

    def _blocked():
        raise RuntimeError("real API calls are disabled in tests")
    monkeypatch.setattr(insights, "_client", _blocked)


@pytest.fixture
def users(db):
    from django.contrib.auth import get_user_model
    from analytics.roles import set_role
    U = get_user_model()
    out = {}
    for name, role in (("admin", "Admin"), ("analyst", "Analyst"), ("viewer", "Viewer")):
        u = U.objects.create_user(name, f"{name}@x.com", "Str0ng!pass-123")
        set_role(u, role)
        out[name] = u
    return out


@pytest.fixture
def dataset(db, users):
    from analytics.models import Dataset
    from analytics.services.ingest import ingest
    ds = Dataset.objects.create(name="Test store", uploaded_by=users["admin"])
    return ingest(ds, "test.csv", make_csv())


@pytest.fixture
def client_for(client, users):
    def login(role):
        client.force_login(users[role])
        return client
    return login
