"""Export a report snapshot to CSV, Excel (.xlsx with native charts) or PDF."""

from __future__ import annotations

import csv
import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mtick  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.chart import BarChart, LineChart, Reference  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table,  # noqa: E402
                                TableStyle)

ACCENT = "#257de0"
INK, MUTED, LINE = "#0f172a", "#5b6475", "#e5e8ef"


def _money(v, sym):
    return "—" if v is None else f"{sym}{v:,.0f}"


def _pct(v, signed=False):
    if v is None:
        return "—"
    return f"{v:+.1f}%" if signed else f"{v:.1f}%"


def kpi_rows(report):
    d, sym = report.data, report.data["dataset"]["currency"]
    k = d["kpis"]
    cur, cp, cy = k["current"], k["change_prev"], k["change_yoy"]
    rows = [("Total sales", _money(cur["sales"], sym), cp.get("sales"), cy.get("sales")),
            ("Orders", f"{cur['orders']:,}", cp.get("orders"), cy.get("orders")),
            ("Customers", f"{cur['customers']:,}", cp.get("customers"), cy.get("customers")),
            ("Avg order value", _money(cur["aov"], sym), cp.get("aov"), cy.get("aov"))]
    if cur.get("profit") is not None:
        rows.insert(1, ("Total profit", _money(cur["profit"], sym), cp.get("profit"), cy.get("profit")))
        rows.append(("Profit margin", _pct(cur["margin"]), None, None))
    return rows


# ----------------------------------------------------------------------------- CSV
def report_csv(report) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    d = report.data
    w.writerow([report.title])
    w.writerow(["Period", report.start.isoformat(), report.end.isoformat()])
    w.writerow(["Filters", "; ".join(f"{k}={v}" for k, v in report.filters.items()) or "none"])
    w.writerow([])
    w.writerow(["Metric", "Value", "Change vs previous period %", "Change vs last year %"])
    for name, val, cp, cy in kpi_rows(report):
        w.writerow([name, val, "" if cp is None else round(cp, 2), "" if cy is None else round(cy, 2)])
    sections = [("Trend", d["trend"], ["label", "sales", "profit", "orders"]),
                ("Categories", d.get("categories"), ["name", "sales", "share", "profit", "margin", "orders"]),
                ("Regions", d.get("regions"), ["name", "sales", "share", "orders"]),
                ("Top products", d.get("products"), ["name", "sales", "share", "orders"])]
    for title, rows, cols in sections:
        if not rows:
            continue
        w.writerow([])
        w.writerow([title])
        w.writerow(cols)
        for r in rows:
            w.writerow([round(r[c], 2) if isinstance(r.get(c), float) else r.get(c) for c in cols])
    ins = report.insights
    w.writerow([])
    w.writerow(["Summary", ins.get("summary", "")])
    for f in ins.get("findings", []):
        w.writerow(["Finding", f])
    for r in ins.get("recommendations", []):
        w.writerow(["Recommendation", f"[{r['priority']}] {r['title']}: {r['detail']}"])
    return ("﻿" + buf.getvalue()).encode("utf-8")


# ----------------------------------------------------------------------------- Excel
HEAD_FILL = PatternFill("solid", fgColor="257DE0")
HEAD_FONT = Font(bold=True, color="FFFFFF")
THIN = Border(bottom=Side(style="thin", color="E5E8EF"))


def _sheet_table(ws, top, headers, rows, money_cols=(), pct_cols=(), sym="$"):
    for j, h in enumerate(headers, 1):
        c = ws.cell(row=top, column=j, value=h)
        c.fill, c.font, c.alignment = HEAD_FILL, HEAD_FONT, Alignment(horizontal="center")
    for i, r in enumerate(rows, top + 1):
        for j, v in enumerate(r, 1):
            c = ws.cell(row=i, column=j, value=v)
            c.border = THIN
            if j - 1 in money_cols:
                c.number_format = f'"{sym}"#,##0'
            elif j - 1 in pct_cols:
                c.number_format = '0.0"%"'
    for j in range(1, len(headers) + 1):
        width = max(len(str(headers[j - 1])), *(len(str(r[j - 1])) for r in rows)) if rows else len(headers[j - 1])
        ws.column_dimensions[get_column_letter(j)].width = min(48, max(12, width + 2))
    return top + len(rows)


def report_xlsx(report) -> bytes:
    d, ins = report.data, report.insights
    sym = d["dataset"]["currency"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws["A1"] = report.title
    ws["A1"].font = Font(bold=True, size=15)
    ws["A2"] = f"{report.start:%d %b %Y} – {report.end:%d %b %Y}  ·  dataset: {d['dataset']['name']}"
    ws["A2"].font = Font(color="5B6475")
    last = _sheet_table(ws, 4, ["Metric", "Value", "vs previous period", "vs last year"],
                        [(n, v, None if cp is None else round(cp, 2), None if cy is None else round(cy, 2))
                         for n, v, cp, cy in kpi_rows(report)], pct_cols=(2, 3))
    r = last + 2
    ws.cell(row=r, column=1, value="Executive summary").font = Font(bold=True, size=12)
    ws.cell(row=r + 1, column=1, value=ins.get("summary", "")).alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(start_row=r + 1, start_column=1, end_row=r + 1, end_column=4)
    ws.row_dimensions[r + 1].height = 75
    r += 3
    ws.cell(row=r, column=1, value="Key findings").font = Font(bold=True, size=12)
    for i, f in enumerate(ins.get("findings", []), 1):
        ws.cell(row=r + i, column=1, value=f"• {f}")
    r += len(ins.get("findings", [])) + 2
    ws.cell(row=r, column=1, value="Recommendations").font = Font(bold=True, size=12)
    _sheet_table(ws, r + 1, ["Priority", "Action", "Detail"],
                 [(x["priority"].title(), x["title"], x["detail"]) for x in ins.get("recommendations", [])])
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["C"].width = 60

    # Trend + native line chart
    tr = d["trend"]
    if tr:
        wt = wb.create_sheet("Trend")
        n = _sheet_table(wt, 1, ["Period", "Sales", "Profit", "Orders"],
                         [(x["label"], round(x["sales"], 2), None if x["profit"] is None else round(x["profit"], 2), x["orders"]) for x in tr],
                         money_cols=(1, 2), sym=sym)
        ch = LineChart()
        ch.title, ch.height, ch.width = f"Sales by {d['grain']}", 8, 22
        ch.add_data(Reference(wt, min_col=2, min_row=1, max_row=n), titles_from_data=True)
        if d.get("has_profit"):
            ch.add_data(Reference(wt, min_col=3, min_row=1, max_row=n), titles_from_data=True)
        ch.set_categories(Reference(wt, min_col=1, min_row=2, max_row=n))
        wt.add_chart(ch, "F2")
    for name, key in (("Categories", "categories"), ("Regions", "regions"), ("Top products", "products")):
        rows = d.get(key)
        if not rows:
            continue
        s = wb.create_sheet(name)
        n = _sheet_table(s, 1, ["Name", "Sales", "Share", "Profit", "Margin", "Orders"],
                         [(x["name"], round(x["sales"], 2), round(x["share"], 2),
                           None if x.get("profit") is None else round(x["profit"], 2),
                           None if x.get("margin") is None else round(x["margin"], 2), x["orders"]) for x in rows],
                         money_cols=(1, 3), pct_cols=(2, 4), sym=sym)
        bc = BarChart()
        bc.type, bc.title, bc.height, bc.width = "bar", f"Sales by {name.lower()}", 9, 18
        bc.add_data(Reference(s, min_col=2, min_row=1, max_row=n), titles_from_data=True)
        bc.set_categories(Reference(s, min_col=1, min_row=2, max_row=n))
        bc.legend = None
        s.add_chart(bc, "H2")
    if d.get("periods"):
        s = wb.create_sheet("Monthly comparison")
        _sheet_table(s, 1, ["Month", "Sales", "Profit", "Orders", "Margin", "MoM change", "YoY change"],
                     [(x["label"], round(x["sales"], 2), None if x["profit"] is None else round(x["profit"], 2), x["orders"],
                       None if x["margin"] is None else round(x["margin"], 2),
                       None if x["change_prev"] is None else round(x["change_prev"], 2),
                       None if x["change_yoy"] is None else round(x["change_yoy"], 2)) for x in d["periods"]],
                     money_cols=(1, 2), pct_cols=(4, 5, 6), sym=sym)
    if d.get("rfm"):
        s = wb.create_sheet("Customer segments")
        _sheet_table(s, 1, ["Segment", "Customers", "Revenue share", "Avg spend", "Action"],
                     [(x["name"], x["customers"], round(x["revenue_share"], 2), round(x["avg_spend"], 2), x["action"])
                      for x in d["rfm"]["segments"]], money_cols=(3,), pct_cols=(2,), sym=sym)
    if d.get("forecast"):
        s = wb.create_sheet("Forecast")
        _sheet_table(s, 1, ["Month", "Forecast", "Low (95%)", "High (95%)"],
                     [(x["month"], round(x["forecast"], 2), round(x["low_95"], 2), round(x["high_95"], 2))
                      for x in d["forecast"]["forecast"]], money_cols=(1, 2, 3), sym=sym)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def records_xlsx(qs, sym="$") -> bytes:
    """Cleaned records of a dataset as one Excel sheet (write-only mode for large files)."""
    wb = Workbook(write_only=True)
    ws = wb.create_sheet("Sales")
    cols = ["order_id", "order_date", "customer", "product", "category", "sub_category", "region", "city",
            "payment_method", "shipping_mode", "quantity", "discount", "sales", "profit"]
    ws.append([c.replace("_", " ").title() for c in cols])
    for row in qs.values_list(*cols).iterator(chunk_size=5000):
        ws.append(list(row))
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


# ----------------------------------------------------------------------------- PDF
def _chart_png(kind, labels, values, title, sym, values2=None, color=ACCENT):
    fig, ax = plt.subplots(figsize=(7.4, 2.7), dpi=160)
    if kind == "line":
        x = range(len(values))
        ax.plot(x, values, color=color, linewidth=2, label="Sales")
        ax.fill_between(x, values, color=color, alpha=.08)
        if values2 and any(v is not None for v in values2):
            ax.plot(x, [v or 0 for v in values2], color="#f47230", linewidth=1.6, label="Profit")
            ax.legend(frameon=False, fontsize=7.5, loc="upper left")
        labels = [lb.replace("Wk ", "")[:-5] if lb[:2].strip().isdigit() or lb.startswith("Wk ") else lb for lb in labels]
        step = max(1, len(labels) // 7)
        ax.set_xticks(list(range(0, len(labels), step)))
        ax.set_xticklabels([labels[i] for i in range(0, len(labels), step)], fontsize=7)
    else:
        y = list(range(len(values)))[::-1]
        ax.barh(y, values, color=color, height=.62)
        ax.set_yticks(y)
        ax.set_yticklabels([lb[:22] for lb in labels], fontsize=7.5)
        ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{sym}{v / 1000:,.0f}K" if v >= 1000 else f"{sym}{v:,.0f}"))
    if kind == "line":
        ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{sym}{v / 1000:,.0f}K" if abs(v) >= 1000 else f"{sym}{v:,.0f}"))
    ax.set_title(title, loc="left", fontsize=9.5, fontweight="bold", color=INK)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color(LINE)
    ax.spines["bottom"].set_color(LINE)
    ax.tick_params(colors=MUTED, labelsize=7.5)
    ax.grid(axis="x" if kind == "bar" else "y", color="#eef0f4")
    ax.set_axisbelow(True)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return Image(buf, width=180 * mm, height=180 * mm * 2.7 / 7.4)


def report_pdf(report) -> bytes:
    d, ins = report.data, report.insights
    sym = d["dataset"]["currency"]
    if sym == "₹":          # core PDF fonts have no rupee glyph
        sym = "Rs "
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=16 * mm,
                            bottomMargin=16 * mm, title=report.title, author="CommerceIQ")
    ss = getSampleStyleSheet()
    H1 = ParagraphStyle("h1", parent=ss["Title"], alignment=TA_LEFT, fontSize=18, textColor=colors.HexColor(INK), spaceAfter=2)
    H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12, textColor=colors.HexColor(INK), spaceBefore=10, spaceAfter=5)
    BODY = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9.2, leading=13, textColor=colors.HexColor(INK))
    META = ParagraphStyle("m", parent=BODY, textColor=colors.HexColor(MUTED), fontSize=8.5)
    EYE = ParagraphStyle("e", parent=META, textColor=colors.HexColor(ACCENT), fontName="Helvetica-Bold")
    esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("₹", "Rs ")  # noqa: E731

    def tstyle(numeric_from=1):
        return TableStyle([
            ("FONT", (0, 0), (-1, -1), "Helvetica", 8.5),
            ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(MUTED)),
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor(LINE)),
            ("ALIGN", (numeric_from, 0), (-1, -1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("TOPPADDING", (0, 0), (-1, -1), 4)])

    story = [Paragraph("SALES PERFORMANCE REPORT · " + ("AI-GENERATED INSIGHTS" if ins.get("source") == "ai" else "AUTOMATED INSIGHTS"), EYE),
             Paragraph(esc(report.title), H1),
             Paragraph(f"{report.start:%d %b %Y} – {report.end:%d %b %Y} · dataset {esc(d['dataset']['name'])}"
                       + (" · filters: " + esc(", ".join(f"{k}={v}" for k, v in report.filters.items())) if report.filters else "")
                       + f" · generated {report.created_at:%d %b %Y %H:%M}", META), Spacer(1, 8)]
    krows = kpi_rows(report)
    cells = [Paragraph(f"<font size=8 color='{MUTED}'>{n}</font><br/><font size=13><b>{esc(v)}</b></font>"
                        + (f"<br/><font size=7.5 color='{'#006c10' if cp >= 0 else '#c42b2c'}'>{cp:+.1f}% vs prev</font>" if cp is not None else ""), BODY)
              for n, v, cp, _ in krows]
    grid = [cells[i:i + 3] + [""] * (3 - len(cells[i:i + 3])) for i in range(0, len(cells), 3)]
    kt = Table(grid, colWidths=[60 * mm] * 3)
    kt.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor(LINE)), ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor(LINE)),
                            ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7), ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
    story += [kt, Spacer(1, 8)]
    story += [Paragraph("Executive summary", H2), Paragraph(esc(ins.get("summary", "")), BODY)]
    if d["trend"]:
        story += [Spacer(1, 6), _chart_png("line", [x["label"] for x in d["trend"]], [x["sales"] for x in d["trend"]],
                                           f"Sales by {d['grain']}", sym, [x["profit"] for x in d["trend"]] if d.get("has_profit") else None)]
    story += [Paragraph("Key findings", H2)] + [Paragraph("• " + esc(f), BODY) for f in ins.get("findings", [])]
    recs = ins.get("recommendations", [])
    if recs:
        t = Table([["Priority", "Recommendation"]] + [[r["priority"].upper(), Paragraph(f"<b>{esc(r['title'])}</b><br/>{esc(r['detail'])}", BODY)] for r in recs],
                  colWidths=[22 * mm, 158 * mm])
        t.setStyle(tstyle(numeric_from=9))
        story += [KeepTogether([Paragraph("Recommendations", H2), t])]
    if ins.get("risks"):
        story += [Paragraph("Risks and caveats", H2)] + [Paragraph("• " + esc(x), BODY) for x in ins["risks"]]
    if d.get("categories"):
        cats = [c for c in d["categories"] if not c.get("other")]
        story += [Spacer(1, 6), _chart_png("bar", [c["name"] for c in cats], [c["sales"] for c in cats], "Sales by category", sym)]
    for title, key in (("Top products", "products"), ("Top regions", "regions")):
        rows = d.get(key)
        if rows:
            t = Table([["Name", "Sales", "Share", "Orders"]] + [[esc(r["name"])[:48], _money(r["sales"], sym), _pct(r["share"]), f"{r['orders']:,}"] for r in rows[:10]],
                      colWidths=[95 * mm, 35 * mm, 25 * mm, 25 * mm])
            t.setStyle(tstyle())
            story += [KeepTogether([Paragraph(title, H2), t])]
    if d.get("rfm"):
        t = Table([["Segment", "Customers", "Revenue share", "Action"]] +
                  [[s["name"], f"{s['customers']:,}", _pct(s["revenue_share"]), Paragraph(esc(s["action"]), META)] for s in d["rfm"]["segments"]],
                  colWidths=[32 * mm, 24 * mm, 26 * mm, 98 * mm])
        t.setStyle(tstyle())
        story += [KeepTogether([Paragraph("Customer segments (RFM, last 12 months)", H2), t])]
    fc = d.get("forecast")
    if fc:
        t = Table([["Month", "Forecast", "Low (95%)", "High (95%)"]] +
                  [[x["month"], _money(x["forecast"], sym), _money(x["low_95"], sym), _money(x["high_95"], sym)] for x in fc["forecast"]],
                  colWidths=[45 * mm, 45 * mm, 45 * mm, 45 * mm])
        t.setStyle(tstyle())
        note = ("Seasonal trend model" if fc["seasonal"] else "Linear trend model") + (
            f"; backtest accuracy {100 - fc['mape']:.1f}% (MAPE {fc['mape']:.1f}%)." if fc.get("mape") is not None else ".")
        story += [KeepTogether([Paragraph("Sales forecast (next 6 months, all history)", H2), t, Spacer(1, 3), Paragraph(note, META)])]
    src = (f"Insights written by {ins.get('model', 'Claude')} from the figures in this report." if ins.get("source") == "ai"
           else "Insights generated by CommerceIQ's rule engine from the figures in this report.")
    story += [Spacer(1, 12), Paragraph(src + " Review before acting.", META)]

    def footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor(MUTED))
        canvas.drawString(15 * mm, 9 * mm, "CommerceIQ · confidential")
        canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, f"Page {doc_.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
