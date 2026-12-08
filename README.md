# 🛒 CommerceIQ: E-Commerce Sales Analytics Platform

**🔴 Live demo: [bushrashaikh0802.github.io/e-commerce-sales-analytics](https://bushrashaikh0802.github.io/e-commerce-sales-analytics/)** ·
mirror on [Vercel](https://e-commerce-sales-analytics-six.vercel.app)

[![CI](https://github.com/bushrashaikh0802/e-commerce-sales-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/bushrashaikh0802/e-commerce-sales-analytics/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)
![Claude API](https://img.shields.io/badge/AI-Claude%20API-D97757?logo=anthropic&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-2.x-150458?logo=pandas&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-SQLite%20%7C%20MySQL%208-4479A1?logo=mysql&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-ES2020-F7DF1E?logo=javascript&logoColor=black)
![Chart.js](https://img.shields.io/badge/Chart.js-4.4-FF6384?logo=chartdotjs&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-F2C811?logo=powerbi&logoColor=black)
![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)

An end-to-end sales analytics platform with two parts:

1. **CommerceIQ web app (Django):** sign in with a role, upload CSV or Excel
   files, and the app validates, cleans and stores them. Analyse them with date
   ranges, drill-downs, forecasts and AI-written insights, then publish daily,
   weekly, monthly or custom reports as PDF, Excel or CSV. Schedules email them
   automatically.
2. **Data pipeline and static dashboard:** a tested Python cleaning pipeline, a
   SQL star schema, forecasting and customer-segmentation models, an automated
   insights report, and a browser dashboard that analyses *any* sales CSV with
   nothing uploaded (the live demo above).

![CommerceIQ web app: overview](images/webapp-overview.png)

---

## 🎯 Business questions answered

| Question | Where |
|---|---|
| How are sales, profit and margin trending, and what will next quarter look like? | KPIs + **6-month forecast** with 95% interval and backtest accuracy |
| Which customers are most valuable, and who is about to churn? | **RFM segmentation** (Champions → Hibernating) with recommended actions |
| Which few products drive most revenue? | **Pareto / ABC** classification |
| Do discounts pay off? | Margin by discount band, discount-vs-margin scatter |
| Where and when does demand peak? | Region ranking, month × category heatmap, seasonal indices |
| How do several companies or stores compare? | **Compare companies** view with "A performs X% better" statements |

## 📈 Key results (sample data, 2024)

- **$15.0M** sales, **$3.16M** profit, **21.1%** margin, 16,634 orders from 4,091 customers.
- Forecast accuracy of **96%** (MAPE 4.0% on a 6-month hold-out). November demand runs **1.86×** an average month.
- **Champions** are 25% of customers but generate **51%** of revenue; 492 at-risk customers hold 14%.
- **22 of 56 products** (39%) generate 81% of revenue.
- Orders with 31%+ discounts average a **-9.9%** margin versus 27.9% at full price.

Full write-up: [`reports/business_insights_report.md`](reports/business_insights_report.md) (generated automatically).

---

## ✨ Features

### CommerceIQ web application (`webapp/`, Django)

| Area | What it does |
|---|---|
| **Authentication and roles** | Django auth with three roles enforced on every view and API: **Viewer** (dashboards, reports), **Analyst** (+ upload, reports, AI insights, schedules), **Admin** (+ delete data, manage users, Django admin). Includes an activity log. |
| **Data ingestion** | Upload **CSV or Excel**. Automatic column detection (≈80 header synonyms), a **validation report** (invalid dates or amounts, negative quantities, future dates, blanks, outliers) and **automated cleaning**: duplicates, currency symbols, `dd/mm` vs `mm/dd`, % discounts. Bulk-loaded into an indexed table. |
| **Analytics overview** | Date presets or a **custom date range**, filters (category, region, payment), day/week/month/quarter/year granularity. KPIs with **% change vs the previous period and vs last year**. Monthly / quarterly / yearly comparison (MoM, QoQ, YoY). **Drill-down** category → sub-category → product, and region click-to-filter. Every chart has **Graph / Table / Pie** views. |
| **Predictive analytics** | 6-month **seasonal-trend forecast** with a 95% interval and backtest accuracy, **anomaly detection** (robust z-score on daily or weekly sales), **RFM segmentation**, **Pareto / ABC**. |
| **AI insights** | **Claude** (Anthropic API) writes the executive summary, findings and prioritised recommendations from facts computed from the data, using structured JSON output and only the numbers it is given. With no API key, a deterministic **rule engine** produces the same structure. Every report records which one was used. |
| **Reporting center** | **Daily, weekly, monthly, quarterly and custom** reports saved as snapshots and downloadable as **PDF** (with charts), **Excel** (styled sheets with native Excel charts) or **CSV**. Quick export of any Overview view. |
| **Workflow automation** | **Scheduled reports** (daily / weekly / monthly) that build the report, write insights and **email the PDF**. Run on demand or from cron / Task Scheduler (`manage.py run_scheduled_reports`). |
| **Explore** | Embeds the interactive client-side dashboard below, fed from the database. |
| **Engineering** | Service layer (views stay thin), ORM aggregation with `Trunc*` grouping and composite indexes, JSON API, CSRF / secure cookies / HSTS settings, env-based config, WhiteNoise, Render blueprint, **27 pytest-django tests** (the Claude API is mocked). |

### Interactive dashboard (`dashboard/`)
- **Bring your own data:** import one or several CSV files. Columns are detected automatically (e.g. "Revenue" → Sales, "Purchase Date" → Order Date); a mapping dialog appears when they can't be.
- **Adapts to the data:** sections, charts, filters and KPIs that the file can't support are hidden instead of shown empty.
- **Data quality handled on import:** duplicate rows removed; invalid dates and amounts skipped and reported; currency symbols, `dd/mm` dates and Indian number formats parsed.
- **Every chart has Graph / Table / Pie views.** Filters by year, month, company, category, sub-category, product, region, gender and payment method.
- **Advanced analytics:** seasonal-trend forecast with confidence band, anomaly detection and backtest; RFM segmentation with a downloadable segment list; Pareto (ABC) analysis.
- **Executive report:** one click produces a printable summary (KPIs, findings, recommendations, tables) that can be saved as a PDF.
- **Compare companies:** load one CSV per company for side-by-side KPIs, gaps to the leader, and monthly, yearly, category, product and region comparisons.
- **Polished UX:** dark / light mode, responsive down to phone width, currency switch (₹ uses lakh/crore formatting), searchable and sortable data table, CSV export of the filtered rows.

### Python & automation (`python/`)
| Script | What it does |
|---|---|
| `generate_dataset.py` | Builds a realistic 52k-row raw dataset (seeded) with injected data-quality problems |
| `data_cleaning.py` | 11-step cleaning and feature-engineering pipeline with a printed audit trail |
| `analysis.py` | Reusable analytics module: KPIs, forecast, backtest, anomaly flags, RFM, Pareto, discount bands |
| `generate_report.py` | **Automated insights report:** Markdown findings and recommendations, charts, CSV/JSON outputs |
| `load_to_sql.py` | Loads the star schema into SQLite and runs every query in `sql/analysis_queries.sql` |
| `build_dashboard.py` | Publishes the dashboard |

The dashboard (JavaScript) and `analysis.py` implement **the same models** and produce identical numbers. The tests check this against real data.

### SQL (`sql/`)
- `schema.sql`: star schema (`fact_sales` with `dim_customer`, `dim_product`, `dim_date`), portable to MySQL 8.
- `analysis_queries.sql`: 11 business queries using CTEs and window functions (`LAG`, `RANK`, `ROW_NUMBER`, `NTILE`, running totals, moving averages), covering YoY growth, cohort retention, repeat-purchase rate, RFM scoring, Pareto and shipping performance.

### Quality & CI
- **pytest** suites: `tests/` (10 tests covering forecasting, RFM, Pareto, KPIs, data integrity and a SQL-vs-pandas reconciliation) and `webapp/tests/` (27 tests covering ingestion and validation, ORM metrics vs pandas, AI insights with the API mocked, reports and exports, automation and email, role permissions, the API).
- **GitHub Actions** (`.github/workflows/ci.yml`): runs both suites and Django's deployment checks, regenerates the report, runs the SQL analysis on every push and every Monday, and uploads the report as a build artifact.

---

## 🏗️ Architecture

```mermaid
flowchart LR
    A[generate_dataset.py<br/>raw CSV, 52k rows] --> B[data_cleaning.py<br/>11-step pipeline]
    B --> C[(cleaned CSV / Excel)]
    C --> D[analysis.py<br/>forecast · RFM · Pareto]
    D --> E[generate_report.py<br/>Markdown report + charts]
    C --> F[load_to_sql.py] --> G[(SQLite / MySQL<br/>star schema)]
    G --> H[analysis_queries.sql]
    C --> I[Dashboard<br/>import any CSV]
    I --> J[Executive report<br/>print / PDF]
    K[GitHub Actions] -.tests + report.-> D
    U[CSV / Excel upload] --> V[Django: validate + clean<br/>services/ingest.py]
    V --> W[(SalesRecord table<br/>indexed)]
    W --> X[ORM metrics · drill-down<br/>forecast · RFM · anomalies]
    D -.reused.-> X
    X --> Y[Claude API / rule engine<br/>insights]
    X --> Z[Reports: PDF · Excel · CSV]
    Y --> Z
    S[Schedules + cron] --> Z --> M[Email]
```

## 📷 Screenshots

### Web application

**Report: KPIs vs previous period and last year, insights, prioritised recommendations**
![Report detail](images/webapp-report.png)

**Dataset: validation report, column mapping, searchable records**
![Dataset detail](images/webapp-dataset.png)

<details>
<summary>More web app screenshots</summary>

**Overview: drill-down, pie and table views, AI insights**
![Overview interactions](images/webapp-overview-interact.png)

**Dark mode**
![Dark mode](images/webapp-overview-dark.png)

**Workflow automation and activity log**
![Automation](images/webapp-automation.png)

**Reports center**
![Reports](images/webapp-reports.png)

**Explore: the client-side dashboard fed from the database**
![Explore](images/webapp-explore.png)

**Sign in**
![Login](images/webapp-login.png)

**Mobile**
<img src="images/webapp-mobile.png" width="320" alt="Mobile view">
</details>

### Static dashboard

**Advanced analytics: forecast, RFM segments, recommended actions**
![Advanced analytics](images/dashboard-analytics.png)

**Compare companies: one CSV per company**
![Compare companies](images/dashboard-compare.png)

**One-click executive report (print / save as PDF)**
![Executive report](images/executive-report.png)

<details>
<summary>More screenshots</summary>

**Filtered: 2023 · Electronics**
![Filtered dashboard](images/dashboard-filtered.png)

**Products with the pie-chart view**
![Products](images/dashboard-products.png)

**Geography and seasonality**
![Geography](images/dashboard-geography.png)

**Import screen**
![Import](images/dashboard-import.png)

**Mobile**
<img src="images/dashboard-mobile.png" width="320" alt="Mobile view">

**Full page**
![Full dashboard](images/dashboard-full.png)
</details>

---

## 📂 Project structure

```
e-commerce-sales-analytics/
├── index.html                       # entry point → dashboard
├── webapp/                          # Django web application
│   ├── manage.py
│   ├── commerceiq/                  # settings (env-based), urls, wsgi
│   ├── analytics/
│   │   ├── models.py                # Dataset, SalesRecord, Report, ScheduledReport, ActivityLog
│   │   ├── roles.py                 # Admin / Analyst / Viewer access control
│   │   ├── views.py · urls.py · forms.py
│   │   ├── services/                # ingest, metrics, insights (Claude), reports, exporters, automation
│   │   ├── management/commands/     # setup_demo, run_scheduled_reports
│   │   ├── templates/ · static/     # UI (design system shared with the dashboard)
│   └── tests/                       # pytest-django suite
├── render.yaml                      # one-click deploy on Render
├── dashboard/
│   ├── _template.html               # dashboard source (HTML/CSS/JS)
│   ├── dashboard.html               # published dashboard
│   └── PowerBI_Build_Guide.md       # star schema + DAX to rebuild it in Power BI
├── python/
│   ├── generate_dataset.py          # synthetic raw data (seeded)
│   ├── data_cleaning.py             # cleaning + feature engineering
│   ├── analysis.py                  # forecasting, RFM, Pareto, KPIs
│   ├── generate_report.py           # automated insights report
│   ├── load_to_sql.py               # star schema loader + query runner
│   └── build_dashboard.py
├── sql/
│   ├── schema.sql                   # star schema DDL
│   └── analysis_queries.sql         # 11 business queries
├── reports/                         # generated report, charts, CSV/JSON outputs
├── tests/test_analysis.py           # pytest suite
├── data/{raw,cleaned}/
├── .github/workflows/ci.yml
├── requirements.txt / requirements-dev.txt
└── images/                          # screenshots
```

## ⚙️ Run it locally

**Requirements:** Python 3.10+

```bash
git clone https://github.com/bushrashaikh0802/e-commerce-sales-analytics.git
cd e-commerce-sales-analytics
pip install -r requirements-dev.txt

python python/generate_dataset.py      # 1. raw data          → data/raw/
python python/data_cleaning.py         # 2. clean + features  → data/cleaned/
python python/generate_report.py       # 3. insights report   → reports/
python python/load_to_sql.py --export  # 4. SQL analysis      → data/ecommerce.db, reports/sql/
python python/build_dashboard.py       # 5. dashboard         → dashboard/dashboard.html
python -m pytest -q                    # 6. tests

python -m http.server 8000             # open http://localhost:8000
```

On the dashboard, click **Try sample dataset**, or import your own CSV (only an order date and a sales amount are required).

### Web application

```bash
cd webapp
python manage.py migrate
python manage.py setup_demo --password "Choose-a-password1"   # roles, users admin/analyst/viewer, sample data
python manage.py runserver                                      # open http://127.0.0.1:8000
python -m pytest -q                                             # 27 tests
```

- **AI insights:** set `ANTHROPIC_API_KEY` (or sign in with `ant auth login`). Without credentials, or with `CIQ_AI=off`, the rule engine writes the insights.
- **Scheduled reports:** run `python manage.py run_scheduled_reports` from cron or Windows Task Scheduler (e.g. hourly). Locally, emails are written to `webapp/sent_emails/`; set the `EMAIL_*` variables for SMTP.
- **Configuration:** see `webapp/.env.example`.

## 🚀 Deployment

- **Static dashboard:** it processes data in the browser, so it is hosted for free on **GitHub Pages**
  (Settings → Pages → `main` / root) and **Vercel** (static, no build step).
- **Django app:** needs a Python host. `render.yaml` deploys it on **Render** (free plan): it builds,
  migrates, loads the demo data and runs Gunicorn with `DEBUG=0`, HTTPS redirect, HSTS and secure cookies.
  Set `DEMO_PASSWORD` (and optionally `ANTHROPIC_API_KEY`) in the Render dashboard.

## 🧠 Methods

- **Forecast:** multiplicative seasonal-trend model, `(a + b·t) × S[month]`. Seasonal indices come from the ratio to a linear trend (needs 24+ months); the 95% interval widens with the horizon; accuracy is measured by refitting without the last 6 months (MAPE). Months more than 2.2σ from the model are flagged as anomalies.
- **RFM:** recency (months since the last order), frequency (distinct orders) and monetary value, each scored 1–5 by quintile; segments come from the R score and the average of F and M.
- **Pareto / ABC:** products ranked by revenue. A = first 80% of revenue, B = next 15%, C = the rest.
- **Anomalies (web app):** modified z-score of each day's or week's sales against a centred rolling median, scaled by the median absolute deviation. Large spikes can't hide themselves by inflating the spread.
- **AI insights:** the app computes a compact JSON of verified facts (KPIs, changes, top categories and regions, discount bands, segments, forecast, anomalies). Claude (`claude-opus-5-5`, structured JSON output, refusal fallback) turns them into a summary and prioritised recommendations, with the instruction to use only those numbers. The **rule engine** fallback uses thresholds such as "over 50% from one category" or "more than 10% of revenue at risk", so the output is reproducible and explainable.

## 🗺️ Roadmap

- [x] Realistic dataset generation, cleaning and feature-engineering pipeline
- [x] Interactive dashboard, Power BI build guide, GitHub Pages + Vercel deployment
- [x] CSV import of any sales data, company comparison, Graph/Table/Pie chart views
- [x] SQL star schema and analysis queries
- [x] Forecasting, RFM segmentation, Pareto analysis, anomaly detection
- [x] Automated business-insights report and executive PDF report
- [x] Unit tests and CI (GitHub Actions)
- [x] Django web app: authentication, roles, CSV/Excel upload with validation, database storage
- [x] AI-written insights (Claude API) with a rule-based fallback
- [x] Daily / weekly / monthly / custom reports as PDF, Excel and CSV; scheduled email delivery
- [ ] PostgreSQL and a background task queue for very large uploads
- [ ] Ask-your-data chat (natural-language questions over the dataset)

---

## 👤 Author

**Bushra Shaikh**: Data Analyst | AI Automation
MSc, Data Science & Business Analytics

📧 [shaikhbhushra7@gmail.com](mailto:shaikhbhushra7@gmail.com) ·
🔗 [LinkedIn](https://www.linkedin.com/in/bhushra-shaikh-0b66a9220/) ·
💻 [GitHub](https://github.com/bushrashaikh0802)
