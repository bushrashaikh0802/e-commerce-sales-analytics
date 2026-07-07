# 🛒 E-Commerce Sales Analytics Dashboard

An end-to-end data analytics project that takes raw e-commerce order data through
cleaning, feature engineering, and interactive dashboarding — built to reflect
how sales analytics is actually done inside a company, not a beginner tutorial.

> **Stack:** Python · Pandas · NumPy · SQL (MySQL) · Power BI · Excel

---

## 📌 Overview

The project analyzes **~50,000 e-commerce orders (2022–2024)** to answer real
business questions: *Which products and categories drive revenue? Where are the
most valuable customers? How do discounts affect profitability? Where is demand
seasonal?* The output is an **interactive dashboard** with live filtering plus a
reproducible analysis pipeline.

## 🎯 Objectives

- Turn messy, real-world-style order data into a clean, analysis-ready dataset.
- Surface actionable insights on sales, profit, customers, and products.
- Deliver an interactive dashboard business users can explore themselves.
- Provide a reproducible, well-documented, version-controlled workflow.

## 🧰 Tech Stack

| Area | Tools |
|------|-------|
| Data cleaning & analysis | Python, Pandas, NumPy |
| Visualization | Power BI, Chart.js (HTML dashboard), Matplotlib/Seaborn |
| Database & querying | MySQL |
| Reporting | Excel |
| Version control | Git / GitHub |

---

## 📂 Project Structure

```
Ecommerce-Sales-Analytics/
├── data/
│   ├── raw/          # raw generated dataset (git-ignored; regenerate via script)
│   └── cleaned/      # analysis-ready dataset (CSV + Excel)
├── python/
│   ├── generate_dataset.py   # builds the realistic raw dataset
│   ├── data_cleaning.py      # cleaning + feature-engineering pipeline
│   └── build_dashboard.py    # compiles the interactive HTML dashboard
├── dashboard/
│   ├── dashboard.html            # ← open this: interactive dashboard
│   └── PowerBI_Build_Guide.md    # data model + DAX to rebuild in Power BI
├── sql/              # SQL schema + analysis queries  (🚧 in progress)
├── reports/          # business report / insights      (🚧 in progress)
├── images/           # dashboard screenshots for this README
├── requirements.txt
└── README.md
```

---

## 📊 Dataset

A synthetic but realistic dataset of **49,960 cleaned order records** with a
consistent customer base (~4,700 customers) and product catalogue (56 SKUs)
across 6 categories, 12 states, and 3 years. Columns include order & customer
details, product hierarchy (category / sub-category / brand), quantity, unit
price, discount, sales, cost, profit, dates, payment method, and shipping mode.

The raw file is intentionally *dirty* — duplicates, missing values, mixed date
formats, inconsistent casing, invalid records, and outliers — so the cleaning
pipeline demonstrates genuine data-quality work.

---

## ⚙️ How to Run

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Generate the raw dataset
python python/generate_dataset.py

# 3. Clean it + engineer features  (writes data/cleaned/)
python python/data_cleaning.py

# 4. Build the interactive dashboard  (writes dashboard/dashboard.html)
python python/build_dashboard.py
```

Then open **`dashboard/dashboard.html`** in any browser.

---

## 📈 Dashboard

A single-file, fully interactive dashboard with **live cross-filtering** — every
visual recomputes as you change the slicers (Year, Category, Sub-Category,
Gender, Payment Method, State).

**KPIs:** Total Sales · Total Profit · Total Orders · Total Customers · Avg Order
Value · Profit Margin (each with a monthly sparkline).

**Visuals:** monthly sales & profit trend · category & sub-category breakdowns ·
top products · top customers · revenue by state · payment mix · category treemap ·
discount-impact analysis · profit waterfall · discount-vs-margin scatter · age &
gender demographics · month × category heatmap · shipping performance.

> 📷 _Add screenshots here_ — open `dashboard.html`, capture a full view and one
> with a filter applied, save them to `images/`, and embed them:
> `![Dashboard](images/dashboard-overview.png)`

A Power BI version can be rebuilt from **`dashboard/PowerBI_Build_Guide.md`**,
which includes the full star-schema data model and every DAX measure.

---

## 🗺️ Roadmap

- [x] Realistic dataset generation
- [x] Data cleaning & feature engineering pipeline
- [x] Interactive dashboard + Power BI build guide
- [ ] SQL schema and 30+ analysis queries (`sql/`)
- [ ] Exploratory data analysis notebook + charts (`images/`)
- [ ] Written business insights & recommendations report (`reports/`)

---

## 👤 Author

**Bushra Shaikh** — Data Analyst
📧 Shaikhbhushra7@gmail.com · 🔗 [LinkedIn](https://linkedin.com/in/bushra-shaikh) · 💻 [GitHub](https://github.com/bushra-shaikh)

_MSc, Data Science & Business Analytics_
