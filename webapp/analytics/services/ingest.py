"""Automated ingestion: read CSV / Excel, map columns, validate, clean, load.

Every problem found is recorded as an *issue* (level, code, message, count)
so the user sees exactly what was detected and what was done about it.
"""

from __future__ import annotations

import io
import logging
import re

import numpy as np
import pandas as pd
from django.db import transaction

from ..models import Dataset, SalesRecord

log = logging.getLogger("analytics")

# Header synonyms (normalised: lowercase, alphanumerics only). Order matters: first match wins.
SYNONYMS = {
    "order_id": ["orderid", "ordernumber", "orderno", "invoiceid", "invoiceno", "invoicenumber", "transactionid", "orderref", "order"],
    "order_date": ["orderdate", "date", "purchasedate", "invoicedate", "transactiondate", "orderdatetime", "createdat", "orderedat", "saledate", "orderplaced"],
    "sales": ["sales", "revenue", "salesamount", "totalsales", "netsales", "amount", "totalamount", "ordervalue", "total",
              "grosssales", "gmv", "salesrevenue", "totalprice", "linetotal", "totalrevenue", "saleamount", "netamount",
              "revenueinr", "salesinr", "salesusd", "revenueusd"],
    "profit": ["profit", "netprofit", "grossprofit", "profitamount", "totalprofit"],
    "cost": ["cost", "totalcost", "cogs", "costamount"],
    "quantity": ["quantity", "qty", "units", "unitssold", "orderquantity", "quantityordered"],
    "unit_price": ["unitprice", "price", "sellingprice", "priceeach", "itemprice"],
    "discount": ["discount", "discountrate", "discountpct", "discountpercent", "discountpercentage"],
    "category": ["category", "productcategory", "department", "productline", "segment"],
    "sub_category": ["subcategory", "productsubcategory", "subcat", "producttype"],
    "product": ["productname", "product", "itemname", "item", "productdescription", "sku", "productid"],
    "customer": ["customerid", "customername", "customer", "clientid", "client", "clientname", "userid", "buyer"],
    "region": ["region", "state", "statename", "province", "territory", "country"],
    "city": ["city", "town"],
    "payment_method": ["paymentmethod", "payment", "paymenttype", "paymentmode"],
    "shipping_mode": ["shippingmode", "shipmode", "shippingmethod", "shipping", "deliverymode"],
}
FIELD_LABELS = {"order_id": "Order ID", "order_date": "Order date", "sales": "Sales", "profit": "Profit", "cost": "Cost",
                "quantity": "Quantity", "unit_price": "Unit price", "discount": "Discount", "category": "Category",
                "sub_category": "Sub-category", "product": "Product", "customer": "Customer", "region": "Region",
                "city": "City", "payment_method": "Payment method", "shipping_mode": "Shipping mode"}
TEXT_FIELDS = ["customer", "product", "category", "sub_category", "region", "city", "payment_method", "shipping_mode"]
MAX_ROWS = 500_000


class IngestError(Exception):
    """A problem that makes the file unusable (missing required columns, unreadable file)."""


def norm(h) -> str:
    return re.sub(r"[^a-z0-9]", "", str(h).lower())


def map_columns(headers: list[str]) -> dict[str, str]:
    nh = {norm(h): h for h in headers}
    used, mapping = set(), {}
    for field, syns in SYNONYMS.items():
        for s in syns:
            h = nh.get(s)
            if h is not None and h not in used:
                mapping[field] = h
                used.add(h)
                break
    return mapping


def read_table(name: str, data: bytes) -> pd.DataFrame:
    """Read CSV (any common encoding / delimiter) or Excel into an all-string DataFrame."""
    lower = name.lower()
    try:
        if lower.endswith((".xlsx", ".xlsm")):
            df = pd.read_excel(io.BytesIO(data), dtype=str, engine="openpyxl")
        elif lower.endswith(".csv") or lower.endswith(".txt"):
            text = None
            for enc in ("utf-8-sig", "cp1252", "latin-1"):
                try:
                    text = data.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            df = pd.read_csv(io.StringIO(text), dtype=str, sep=None, engine="python", skip_blank_lines=True)
        else:
            raise IngestError("Unsupported file type. Upload a .csv or .xlsx file.")
    except IngestError:
        raise
    except Exception as e:  # noqa: BLE001
        raise IngestError(f"The file could not be read: {e}") from e
    df.columns = [str(c).strip() for c in df.columns]
    df = df.loc[:, [c for c in df.columns if c and not c.lower().startswith("unnamed")]]
    if df.empty:
        raise IngestError("The file has no data rows.")
    if len(df) > MAX_ROWS:
        raise IngestError(f"The file has {len(df):,} rows; the limit is {MAX_ROWS:,}.")
    return df


_NUM_JUNK = re.compile(r"(?i)\b(rs|inr|usd|eur|gbp)\b\.?|[^0-9.\-eE()]")


def to_number(s: pd.Series) -> pd.Series:
    t = s.fillna("").astype(str).str.strip()
    neg = t.str.match(r"^\(.*\)$")
    t = t.str.replace(_NUM_JUNK, "", regex=True).str.replace(r"[()]", "", regex=True)
    out = pd.to_numeric(t, errors="coerce")
    return out.where(~neg, -out)


def detect_currency(s: pd.Series) -> str | None:
    sample = " ".join(s.dropna().astype(str).head(300))
    for sym, pat in (("₹", r"₹|\bRs\.?|\bINR\b"), ("€", r"€|\bEUR\b"), ("£", r"£|\bGBP\b"), ("$", r"\$|\bUSD\b")):
        if re.search(pat, sample, re.I):
            return sym
    return None


COUNTRY_CURRENCY = {"india": "₹", "united states": "$", "usa": "$", "us": "$",
                    "united kingdom": "£", "uk": "£"}


def currency_from_country(df: pd.DataFrame) -> str | None:
    """Fallback when amounts carry no symbol: a Country column that is mostly (80%+) one known country."""
    for c in df.columns:
        if re.fullmatch(r"\s*country(\s*name|\s*/\s*region)?\s*", str(c), re.I):
            v = df[c].dropna().astype(str).str.strip().str.lower().head(500)
            v = v[v != ""]
            if len(v):
                top = v.value_counts()
                if top.iloc[0] >= 0.8 * len(v):
                    return COUNTRY_CURRENCY.get(top.index[0])
    return None


def parse_dates(s: pd.Series) -> pd.Series:
    """Parse mixed date formats; decide day-first vs month-first from the data itself."""
    t = s.fillna("").astype(str).str.strip()
    m = t.str.extract(r"^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})")
    a, b = pd.to_numeric(m[0], errors="coerce"), pd.to_numeric(m[1], errors="coerce")
    dayfirst = (a > 12).sum() > (b > 12).sum()
    out = pd.to_datetime(t, errors="coerce", dayfirst=dayfirst, format="mixed")
    return out


def validate_and_clean(df: pd.DataFrame, overrides: dict | None = None):
    """Return (clean DataFrame with canonical columns, report dict)."""
    mapping = map_columns(list(df.columns))
    if overrides:
        mapping.update({k: v for k, v in overrides.items() if v in df.columns})
    issues, n_in = [], len(df)

    def issue(level, code, message, count=None, column=None):
        issues.append({"level": level, "code": code, "message": message, "count": count, "column": column})

    has_sales = "sales" in mapping or ("quantity" in mapping and "unit_price" in mapping)
    missing = [lbl for ok, lbl in ((("order_date" in mapping), "order date"), (has_sales, "sales amount")) if not ok]
    if missing:
        raise IngestError(
            "Required column(s) not found: " + ", ".join(missing) +
            f". Columns in the file: {', '.join(map(str, df.columns[:25]))}. "
            "Rename them (e.g. 'Order Date', 'Sales') or use the column mapping fields.")

    # 1. exact duplicate rows
    dups = int(df.duplicated().sum())
    if dups:
        df = df.drop_duplicates()
        issue("warning", "duplicates", f"{dups:,} exact duplicate rows removed.", dups)

    out = pd.DataFrame(index=df.index)
    raw_sales = df[mapping["sales"]] if "sales" in mapping else None

    # 2. dates
    out["order_date"] = parse_dates(df[mapping["order_date"]])
    bad_dates = int(out["order_date"].isna().sum())
    if bad_dates:
        issue("warning", "invalid_dates", f"{bad_dates:,} rows had a missing or unreadable order date and were skipped.",
              bad_dates, mapping["order_date"])
    future = int((out["order_date"] > pd.Timestamp.now().normalize() + pd.Timedelta(days=1)).sum())
    if future:
        issue("warning", "future_dates", f"{future:,} rows are dated in the future (kept; check the source system).", future)

    # 3. numbers
    qty = to_number(df[mapping["quantity"]]) if "quantity" in mapping else pd.Series(1.0, index=df.index)
    disc = to_number(df[mapping["discount"]]) if "discount" in mapping else pd.Series(0.0, index=df.index)
    disc = disc.fillna(0)
    if disc.max() > 1:
        disc = disc / 100
        issue("info", "discount_scaled", "Discount looked like percentages (e.g. 15) and was converted to fractions (0.15).")
    out["discount"] = disc.clip(0, 1)
    if "sales" in mapping:
        out["sales"] = to_number(df[mapping["sales"]])
    else:
        out["sales"] = qty * to_number(df[mapping["unit_price"]]) * (1 - out["discount"])
        issue("info", "sales_computed", "Sales computed as quantity × unit price × (1 − discount).")
    bad_sales = int(out["sales"].isna().sum())
    if bad_sales:
        issue("warning", "invalid_sales", f"{bad_sales:,} rows had a missing or non-numeric sales amount and were skipped.",
              bad_sales, mapping.get("sales"))
    out["quantity"] = qty.fillna(1)
    neg_qty = int((out["quantity"] <= 0).sum())
    if neg_qty:
        issue("warning", "non_positive_quantity", f"{neg_qty:,} rows had zero or negative quantity (returns?) and were skipped.", neg_qty)
    if "profit" in mapping:
        out["profit"] = to_number(df[mapping["profit"]])
    elif "cost" in mapping:
        out["profit"] = out["sales"] - to_number(df[mapping["cost"]])
        issue("info", "profit_computed", "Profit computed as sales − cost.")
    else:
        out["profit"] = np.nan

    # 4. text dimensions
    for f in TEXT_FIELDS:
        if f in mapping:
            col = df[mapping[f]].fillna("").astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
            blanks = int((col == "").sum())
            if blanks:
                issue("info", "missing_values", f"{blanks:,} blank values in '{mapping[f]}' set to 'Unknown'.", blanks, mapping[f])
            out[f] = col.where(col != "", "Unknown").str.slice(0, 160)
        else:
            out[f] = "Unknown"
    if "order_id" in mapping:
        oid = df[mapping["order_id"]].fillna("").astype(str).str.strip()
        gen = oid == ""
        out["order_id"] = oid.where(~gen, pd.Series([f"ROW-{i}" for i in range(len(oid))], index=oid.index))
    else:
        out["order_id"] = [f"ROW-{i + 1}" for i in range(len(out))]
        issue("info", "no_order_id", "No order ID column: each row is counted as one order.")

    # 5. drop unusable rows
    keep = out["order_date"].notna() & out["sales"].notna() & (out["quantity"] > 0)
    out = out.loc[keep].copy()
    if out.empty:
        raise IngestError("No rows had both a readable order date and a numeric sales amount.")

    # 6. outliers (flag only — real big orders happen)
    q1, q3 = out["sales"].quantile([0.25, 0.75])
    upper = q3 + 3 * (q3 - q1)
    n_out = int((out["sales"] > upper).sum()) if q3 > q1 else 0
    if n_out:
        issue("info", "outliers", f"{n_out:,} unusually large order lines (above {upper:,.0f}) flagged; kept in the data.", n_out)
    neg_sales = int((out["sales"] < 0).sum())
    if neg_sales:
        issue("warning", "negative_sales", f"{neg_sales:,} rows have negative sales (refunds?) and were kept.", neg_sales)

    caps = [f for f in TEXT_FIELDS if f in mapping]
    if out["profit"].notna().any():
        caps.append("profit")
    if "discount" in mapping:
        caps.append("discount")
    if "quantity" in mapping:
        caps.append("quantity")
    if "order_id" in mapping:
        caps.append("order_id")

    report = {
        "issues": issues,
        "rows_received": n_in,
        "rows_loaded": int(len(out)),
        "rows_dropped": int(n_in - dups - len(out)),
        "duplicates_removed": dups,
        "column_map": mapping,
        "unmapped_columns": [c for c in df.columns if c not in mapping.values()],
        "capabilities": caps,
        "currency": (detect_currency(raw_sales) if raw_sales is not None else None) or currency_from_country(df),
        "missing_by_column": {c: int(v) for c, v in df.isna().sum().items() if v},
    }
    if not issues:
        issue("ok", "clean", "No data-quality problems found.")
    return out.reset_index(drop=True), report


@transaction.atomic
def load_records(dataset: Dataset, clean: pd.DataFrame, report: dict, batch_size: int = 5000):
    dataset.records.all().delete()
    profit = clean["profit"].astype(object).where(clean["profit"].notna(), None)
    cols = ["order_id", "customer", "product", "category", "sub_category", "region", "city",
            "payment_method", "shipping_mode"]
    rows = zip(*(clean[c].tolist() for c in cols), clean["order_date"].dt.date.tolist(),
               clean["quantity"].tolist(), clean["discount"].tolist(), clean["sales"].tolist(), profit.tolist())
    buf = []
    for (oid, cust, prod, cat, sub, reg, city, pay, ship, d, q, disc, s, p) in rows:
        buf.append(SalesRecord(dataset=dataset, order_id=oid[:64], customer=cust[:120], product=prod, category=cat[:80],
                               sub_category=sub[:80], region=reg[:80], city=city[:80], payment_method=pay[:40],
                               shipping_mode=ship[:40], order_date=d, quantity=float(q), discount=float(disc),
                               sales=float(s), profit=None if p is None else float(p)))
        if len(buf) >= batch_size:
            SalesRecord.objects.bulk_create(buf)
            buf = []
    if buf:
        SalesRecord.objects.bulk_create(buf)

    dataset.rows_received = report["rows_received"]
    dataset.row_count = report["rows_loaded"]
    dataset.rows_dropped = report["rows_dropped"]
    dataset.duplicates_removed = report["duplicates_removed"]
    dataset.column_map = report["column_map"]
    dataset.capabilities = report["capabilities"]
    dataset.validation = {k: report[k] for k in ("issues", "unmapped_columns", "missing_by_column")}
    dataset.date_min = clean["order_date"].min().date()
    dataset.date_max = clean["order_date"].max().date()
    dataset.currency = report.get("currency") or dataset.currency or "$"
    dataset.status = Dataset.Status.READY
    dataset.error = ""
    dataset.save()


def ingest(dataset: Dataset, filename: str, data: bytes, overrides: dict | None = None) -> Dataset:
    """Full pipeline; marks the dataset FAILED with a readable message instead of raising."""
    try:
        df = read_table(filename, data)
        clean, report = validate_and_clean(df, overrides)
        load_records(dataset, clean, report)
        log.info("Dataset %s loaded: %s rows", dataset.pk, dataset.row_count)
    except IngestError as e:
        dataset.status, dataset.error = Dataset.Status.FAILED, str(e)
        dataset.save(update_fields=["status", "error"])
    return dataset
