# Power BI Build Guide — CommerceIQ Sales Dashboard

This guide rebuilds the same dashboard in **Power BI Desktop** from
`data/cleaned/ecommerce_sales_clean.csv`. It mirrors the interactive HTML
version (`dashboard/dashboard.html`) so you can show either — or both — in
interviews. A recruiter who asks *"walk me through your data model"* will get a
proper star schema and DAX, not a single flat sheet.

---

## 1. Load the data

1. **Home → Get Data → Text/CSV** → select `ecommerce_sales_clean.csv`.
2. In the preview, click **Transform Data** to open Power Query.
3. Confirm column types (Power Query usually infers correctly after our
   cleaning step): `Order Date`/`Ship Date` = Date, money columns = Decimal,
   `Quantity`/`Age`/`Year`/`Month` = Whole Number.
4. Rename the query to **`Fact_Sales`** and **Close & Apply**.

> The data is already clean, so Power Query stays light. In an interview, note
> that you deliberately did the heavy cleaning in Python (`data_cleaning.py`) so
> the logic is version-controlled and reproducible, rather than trapped in
> click-based Power Query steps.

---

## 2. Build a star schema

A flat table works, but a star schema is what separates a portfolio project from
a tutorial. Create these dimension tables with **Modeling → New Table** (DAX):

```DAX
Dim_Date =
VAR MinDate = MIN ( Fact_Sales[Order Date] )
VAR MaxDate = MAX ( Fact_Sales[Order Date] )
RETURN
ADDCOLUMNS (
    CALENDAR ( DATE ( YEAR(MinDate), 1, 1 ), DATE ( YEAR(MaxDate), 12, 31 ) ),
    "Year",        YEAR ( [Date] ),
    "Quarter",     "Q" & QUARTER ( [Date] ),
    "Month No",    MONTH ( [Date] ),
    "Month",       FORMAT ( [Date], "MMM" ),
    "Month Year",  FORMAT ( [Date], "MMM YYYY" ),
    "Weekday",     FORMAT ( [Date], "dddd" ),
    "Weekday No",  WEEKDAY ( [Date], 2 )
)
```

```DAX
Dim_Customer =
SUMMARIZE (
    Fact_Sales,
    Fact_Sales[Customer ID], Fact_Sales[Customer Name],
    Fact_Sales[Gender], Fact_Sales[Customer Age Group],
    Fact_Sales[State], Fact_Sales[City], Fact_Sales[Country]
)
```

```DAX
Dim_Product =
SUMMARIZE (
    Fact_Sales,
    Fact_Sales[Product ID], Fact_Sales[Product Name],
    Fact_Sales[Category], Fact_Sales[Sub-Category], Fact_Sales[Brand]
)
```

**Relationships** (Model view — drag to connect, all *single-direction,
one-to-many* from dimension → fact):

| From (1) | To (many) | Key |
|---|---|---|
| `Dim_Date[Date]` | `Fact_Sales[Order Date]` | Date |
| `Dim_Customer[Customer ID]` | `Fact_Sales[Customer ID]` | Customer ID |
| `Dim_Product[Product ID]` | `Fact_Sales[Product ID]` | Product ID |

Mark `Dim_Date` as a date table: **Table tools → Mark as date table → Date**.

---

## 3. Core DAX measures

Create a blank measures table (`Enter Data` → name it `_Measures`) and add:

```DAX
Total Sales      = SUM ( Fact_Sales[Sales] )
Total Cost       = SUM ( Fact_Sales[Cost] )
Total Profit     = SUM ( Fact_Sales[Profit] )
Total Quantity   = SUM ( Fact_Sales[Quantity] )
Total Orders     = DISTINCTCOUNT ( Fact_Sales[Order ID] )
Total Customers  = DISTINCTCOUNT ( Fact_Sales[Customer ID] )

Avg Order Value  = DIVIDE ( [Total Sales], [Total Orders] )
Profit Margin %  = DIVIDE ( [Total Profit], [Total Sales] )
Avg Discount %   = AVERAGE ( Fact_Sales[Discount] )
```

**Time intelligence (year-over-year growth for KPI deltas):**

```DAX
Sales PY   = CALCULATE ( [Total Sales], DATEADD ( Dim_Date[Date], -1, YEAR ) )
Sales YoY %= DIVIDE ( [Total Sales] - [Sales PY], [Sales PY] )

Profit PY  = CALCULATE ( [Total Profit], DATEADD ( Dim_Date[Date], -1, YEAR ) )
Profit YoY %= DIVIDE ( [Total Profit] - [Profit PY], [Profit PY] )
```

**Customer analytics:**

```DAX
-- Customer Lifetime Value (average revenue per customer)
CLV = DIVIDE ( [Total Sales], [Total Customers] )

-- Repeat customers = customers with more than one distinct order
Repeat Customers =
COUNTROWS (
    FILTER (
        VALUES ( Fact_Sales[Customer ID] ),
        CALCULATE ( DISTINCTCOUNT ( Fact_Sales[Order ID] ) ) > 1
    )
)

Repeat Rate % = DIVIDE ( [Repeat Customers], [Total Customers] )

-- Avg delivery time
Avg Delivery Days = AVERAGE ( Fact_Sales[Delivery Days] )
```

---

## 4. Build the visuals

Match the HTML layout. Drag these onto the canvas (fields → visual):

| # | Visual type | Fields / measures |
|---|---|---|
| KPI cards | 6 × Card | Total Sales, Total Profit, Total Orders, Total Customers, Avg Order Value, Profit Margin % (add Sales YoY % / Profit YoY % as callout deltas) |
| Monthly trend | Line chart | Axis: `Dim_Date[Month Year]`; Values: Total Sales, Total Profit |
| Sales by Category | Donut | Legend `Category`; Values Total Sales |
| Sales by Sub-Category | Clustered bar | Axis `Sub-Category`; Values Total Sales |
| Top 10 Products | Bar + **Top N filter** | Axis `Product Name`; Top 10 by Total Sales |
| Top 10 Customers | Table + Top N filter | `Customer Name`, Total Sales; Top 10 |
| Revenue by State | **Filled Map** or bar | Location `State`; Color saturation Total Sales |
| City Analysis | Bar | Axis `City`; Values Total Sales |
| Payment Method | Donut | Legend `Payment Method`; Values Total Orders |
| Shipping Analysis | Clustered column | Axis `Shipping Mode`; Total Orders + Avg Delivery Days |
| Discount Impact | Column | Axis: discount band (create a calc column); Values Profit Margin % |
| Age Distribution | Column | Axis `Customer Age Group`; Values Total Sales |
| Gender Distribution | Donut | Legend `Gender`; Values Total Sales |
| Tree Map | Treemap | Group `Category` → `Sub-Category`; Values Total Sales |
| Waterfall | Waterfall | Category `Category`; Y Total Profit |
| Scatter | Scatter | X Avg Discount %, Y Profit Margin %, Legend `Category`, details `Product Name` |
| Heat Map | Matrix (conditional format) | Rows `Month`, Columns `Category`, Values Total Sales, background color scale |

Discount-band calculated column (on `Fact_Sales`):

```DAX
Discount Band =
SWITCH ( TRUE (),
    Fact_Sales[Discount] = 0, "0%",
    Fact_Sales[Discount] <= 0.10, "1-10%",
    Fact_Sales[Discount] <= 0.20, "11-20%",
    Fact_Sales[Discount] <= 0.30, "21-30%",
    "31-40%"
)
```

---

## 5. Slicers

Add slicers (Visual: Slicer) for: **Year, Month, State, City, Category,
Sub-Category, Gender, Payment Method**. Set Year/Month to *dropdown* to save
canvas space. Use **Format → Edit interactions** to make sure slicers
cross-filter every visual (this is the equivalent of the HTML dashboard's live
recompute).

---

## 6. Theme (match the HTML colours)

**View → Themes → Browse for themes** and load a JSON file with this content so
the Power BI report uses the same palette:

```json
{
  "name": "CommerceIQ",
  "dataColors": ["#4338CA","#059669","#F59E0B","#0EA5E9","#8B5CF6","#E11D48","#14B8A6","#F97316"],
  "background": "#F4F6FB",
  "foreground": "#151B2E",
  "tableAccent": "#4338CA"
}
```

Set page background to `#F4F6FB`, card/visual backgrounds to white with a
subtle shadow, and use **Space Grotesk** for card titles / **Segoe UI** for body
to echo the web version.

---

## 7. Save & publish

- Save as `dashboard/PowerBI.pbix`.
- **Home → Publish** to the Power BI Service to get a shareable link, or
  **File → Export → PDF** for a static copy in `reports/`.
- Screenshot the final report into `images/` for the GitHub README.
