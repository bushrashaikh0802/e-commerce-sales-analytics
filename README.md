# 🛒 E-Commerce Sales Analytics Dashboard

**🔴 Live demo: [bushrashaikh0802.github.io/e-commerce-sales-analytics](https://bushrashaikh0802.github.io/e-commerce-sales-analytics/)**

An end-to-end data analytics project that takes raw, messy e-commerce order data
through a reproducible **cleaning and feature-engineering pipeline** and into an
**interactive, cross-filtering dashboard**. It's built to reflect how sales
analytics is done inside a company, not as a beginner tutorial.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-2.x-150458?logo=pandas&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)
![Chart.js](https://img.shields.io/badge/Chart.js-4.4-FF6384?logo=chartdotjs&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-F2C811?logo=powerbi&logoColor=black)
![MySQL](https://img.shields.io/badge/MySQL-4479A1?logo=mysql&logoColor=white)

![Dashboard overview](images/dashboard-overview.png)

---

## 📌 Project Overview

The project analyzes **49,960 cleaned e-commerce orders (Jan 2022 – Dec 2024)**
to answer real business questions:

- Which products and categories drive revenue and profit?
- Who are the most valuable customers, and where are they?
- How do discounts affect profitability?
- When does demand peak, and how seasonal is it?

The output is a **live, browser-based dashboard** where every KPI and chart
recomputes instantly as you change the filters, similar to a Power BI report,
plus a fully reproducible Python pipeline behind it.

## 🧰 Technologies Used

| Area | Tools |
|------|-------|
| Data generation, cleaning & feature engineering | Python, Pandas, NumPy |
| Interactive dashboard | HTML, CSS, JavaScript, Chart.js |
| BI reporting | Power BI (star schema + DAX build guide), Excel |
| Database & querying | SQL (MySQL) |
| Hosting & version control | GitHub Pages, Git |

## ✨ Key Features

**Data pipeline**
- Generates a realistic dataset of 52,000 raw orders (fixed seed, fully reproducible) with deliberately injected data-quality problems.
- 11-step cleaning pipeline: whitespace and casing standardization, duplicate removal, type fixing, mixed-format date parsing, invalid-record removal, missing-value imputation, IQR outlier capping and financial reconciliation (`Sales = Qty × Price × (1 − Discount)`, `Profit = Sales − Cost`).
- Engineered features: Profit Margin, Customer Age Group, Order Value Segment, Delivery Days, Year / Quarter / Month / Weekday.
- Prints a data-quality audit report and exports analysis-ready CSV and Excel files.

**Interactive dashboard**
- **6 KPI cards** with monthly sparklines: Total Sales, Total Profit, Total Orders, Total Customers, Avg Order Value, Profit Margin.
- **Live cross-filtering** by Year, Category, Sub-Category, Gender, Payment Method and State, with one-click Reset.
- **14 visuals:** monthly sales and profit trend, category doughnut, sub-category bars, Top 10 products, Top 10 customers, revenue by state, payment mix, category treemap, discount-impact bars, profit waterfall, discount-vs-margin scatter, age-group and gender breakdowns, month × category heatmap, and shipping-mode performance.
- Sidebar navigation jumps to the Overview, Products, Customers and Geography sections.
- Fast: 50k rows are encoded column-by-column with integer-coded dimensions, so filtering runs in milliseconds in the browser with no server needed.

## 📷 Screenshots

**Overview: all 49,960 orders**
![Dashboard overview](images/dashboard-overview.png)

**Filtered view: Year = 2023, Category = Electronics**
![Filtered dashboard](images/dashboard-filtered.png)

**Geography, category composition and discount analysis**
![Geography and composition](images/dashboard-geography.png)

<details>
<summary>Full-page view</summary>

![Full dashboard](images/dashboard-full.png)
</details>

---

## 📂 Project Structure

```
e-commerce-sales-analytics/
├── index.html                  # landing page → redirects to the dashboard (GitHub Pages entry point)
├── python/
│   ├── generate_dataset.py     # builds the realistic raw dataset (52,000 rows, seeded)
│   ├── data_cleaning.py        # 11-step cleaning + feature-engineering pipeline
│   └── build_dashboard.py      # compiles the interactive HTML dashboard
├── data/
│   ├── raw/                    # raw dataset (git-ignored; regenerate with the script)
│   └── cleaned/                # analysis-ready dataset (CSV + Excel)
├── dashboard/
│   ├── _template.html          # dashboard layout + JavaScript logic
│   ├── dashboard.html          # ← the generated interactive dashboard
│   └── PowerBI_Build_Guide.md  # star-schema data model + DAX to rebuild in Power BI
├── images/                     # README screenshots
├── requirements.txt
└── README.md
```

## 📊 Dataset

A synthetic but realistic dataset with a consistent customer base (**4,729
customers**) and product catalogue (**56 products**) across **6 categories**,
**17 sub-categories**, **12 US states** and **3 years**. It has 32 columns
covering order and customer details, product hierarchy (category, sub-category
and brand), quantity, unit price, discount, sales, cost, profit, order and ship
dates, payment method and shipping mode.

The raw file is intentionally *dirty* (duplicates, missing values, mixed date
formats, inconsistent casing, invalid records and outliers), so the cleaning
pipeline shows real data-quality work.

---

## ⚙️ Installation & Running Locally

**Requirements:** Python 3.10+

```bash
# 1. Clone the repository
git clone https://github.com/bushrashaikh0802/e-commerce-sales-analytics.git
cd e-commerce-sales-analytics

# 2. Install dependencies
pip install -r requirements.txt

# 3. Generate the raw dataset         → data/raw/ecommerce_sales_raw.csv
python python/generate_dataset.py

# 4. Clean it + engineer features      → data/cleaned/
python python/data_cleaning.py

# 5. Build the interactive dashboard   → dashboard/dashboard.html
python python/build_dashboard.py
```

Then open `dashboard/dashboard.html` in any browser, or serve the folder locally:

```bash
python -m http.server 8000
# visit http://localhost:8000
```

## 🚀 Deployment

The dashboard is a self-contained static page (all data is embedded), so it is
hosted for free on **GitHub Pages** with no server, database or API keys:

1. **Settings → Pages → Build and deployment → Source:** *Deploy from a branch*
2. **Branch:** `main`, folder `/ (root)` → **Save**
3. `index.html` at the repo root redirects to `dashboard/dashboard.html`, and
   `.nojekyll` makes GitHub serve the files as they are.

To update the live site, re-run the pipeline, then commit and push. GitHub Pages
redeploys automatically within a minute or two.

## 📈 Power BI Version

The same dashboard can be rebuilt in Power BI Desktop using
[`dashboard/PowerBI_Build_Guide.md`](dashboard/PowerBI_Build_Guide.md), which
covers the full star-schema data model (fact and dimension tables) and every
DAX measure.

## 🗺️ Roadmap

- [x] Realistic dataset generation
- [x] Data cleaning and feature-engineering pipeline
- [x] Interactive dashboard and Power BI build guide
- [x] Live deployment on GitHub Pages
- [ ] SQL schema and analysis queries (`sql/`)
- [ ] Exploratory data analysis notebook and charts
- [ ] Written business insights and recommendations report

---

## 👤 Author

**Bushra Shaikh**: Data Analyst | AI Automation
MSc, Data Science & Business Analytics

📧 [shaikhbhushra7@gmail.com](mailto:shaikhbhushra7@gmail.com) ·
🔗 [LinkedIn](https://www.linkedin.com/in/bhushra-shaikh-0b66a9220/) ·
💻 [GitHub](https://github.com/bushrashaikh0802)
