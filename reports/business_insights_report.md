# Sales Performance Report: 2024

*Generated automatically on 03 December 2026 by `python/generate_report.py` from
`data/cleaned/ecommerce_sales_clean.csv` (49,960 rows). Findings and recommendations
are rule-based; review them before acting.*

## Headline KPIs (2024, change vs 2023)

| Total sales | Total profit | Orders | Customers | Avg order value | Profit margin |
|---:|---:|---:|---:|---:|---:|
| $14,998,576 (-1.6%) | $3,158,050 (-1.3%) | 16,634 (-0.3%) | 4,091 (+0.9%) | $902 (-1.3%) | 21.1% (+0.1 pts) |

## Key findings

- Sales fell **1.6%** versus 2023 ($15,247,114 → $14,998,576); profit changed -1.3% and margin moved +0.1 points to 21.1%.
- **Electronics** is the largest category with 56.7% of sales, followed by Home & Kitchen (19.9%).
- **Colorado** is the top state with 9.6% of sales.
- Orders with a 31%+ discount average a -9.9% margin versus 27.9% with no discount: a **37.7-point** drop.
- The forecast for **Jan 2025** is $1,189,135 (95% range $1.05M–$1.33M); the next six months total about $6,536,162, up 4.5% on the same months a year earlier.
- Unusual months flagged by the model: Dec 2023 (above expected by $248.56K).
- **Champions** are 25% of customers but bring 51% of revenue.
- **22** of 56 products (39%) generate 81% of revenue (Pareto class A).

## Recommendations

1. Revenue depends heavily on Electronics (57% of sales). Grow the next categories to reduce concentration risk.
2. Deep discounts destroy margin. Cap discounts around 20% or limit them to clearance stock.
3. Demand peaks in Nov (×1.86 the average month) and is weakest in Sep. Plan inventory and campaigns 4–6 weeks ahead of the peak.
4. 492 **at-risk** customers hold 14% of revenue. Launch a win-back campaign (list in `data/rfm_customer_segments.csv`).
5. Reward the 1,004 Champions with loyalty perks and referral offers.
6. Never let the 22 A-class products go out of stock; review the 18 C-class products for delisting or bundling.

## Sales forecast

![Sales forecast](figures/sales_forecast.png)

| Month | Forecast | Low (95%) | High (95%) |
|---|---:|---:|---:|
| Jan 2025 | $1,189,135 | $1,050,159 | $1,328,111 |
| Feb 2025 | $1,009,484 | $868,642 | $1,150,325 |
| Mar 2025 | $1,108,367 | $965,684 | $1,251,049 |
| Apr 2025 | $1,018,910 | $874,410 | $1,163,411 |
| May 2025 | $1,103,085 | $956,790 | $1,249,381 |
| Jun 2025 | $1,107,181 | $959,112 | $1,255,250 |

Model: seasonal trend, `(a + b·t) × seasonal index[month]`.
Backtest: refit without the last 6 months, then scored on them: MAPE **4.0%** (accuracy 96.0%).

## Customer segments (RFM)

![RFM segments](figures/rfm_segments.png)

| Segment | Customers | Revenue share | Avg spend | Recommended action |
|---|---:|---:|---:|---:|
| Champions | 1,004 | 51.4% | $7,685 | Reward them: loyalty perks, early access and referral offers |
| Loyal | 1,012 | 26.6% | $3,940 | Upsell premium products and ask for reviews |
| Promising | 355 | 1.9% | $807 | Onboarding offers that drive a second purchase |
| Needs attention | 345 | 1.8% | $777 | Personalised recommendations and time-limited offers |
| At risk | 492 | 13.9% | $4,236 | Win-back campaign before they churn |
| Hibernating | 883 | 4.4% | $744 | Low-cost reactivation emails only |

## Product concentration (Pareto / ABC)

![Pareto analysis](figures/pareto_products.png)

| Class | Products | Revenue share |
|---|---:|---:|
| A | 22 | 81.0% |
| B | 16 | 14.1% |
| C | 18 | 5.0% |

## Discount impact

![Discount vs margin](figures/discount_margin.png)

| Discount band | Orders | Avg margin | Sales |
|---|---:|---:|---:|
| 0% | 479 | 27.9% | $494,963 |
| 1-10% | 8,607 | 23.9% | $8,203,123 |
| 11-20% | 5,286 | 16.1% | $4,610,739 |
| 21-30% | 1,832 | 4.7% | $1,390,831 |
| 31%+ | 430 | -9.9% | $298,920 |

## Top categories and states

| Category | Sales | Share |
|---|---:|---:|
| Electronics | $8,498,035 | 56.7% |
| Home & Kitchen | $2,983,604 | 19.9% |
| Fashion | $2,010,325 | 13.4% |
| Sports | $975,933 | 6.5% |
| Beauty | $405,549 | 2.7% |
| Books | $125,129 | 0.8% |

| State | Sales | Share |
|---|---:|---:|
| Colorado | $1,444,806 | 9.6% |
| California | $1,390,471 | 9.3% |
| Washington | $1,331,904 | 8.9% |
| Arizona | $1,315,848 | 8.8% |
| Florida | $1,248,654 | 8.3% |
| Texas | $1,247,261 | 8.3% |
| Pennsylvania | $1,229,871 | 8.2% |
| Massachusetts | $1,205,769 | 8.0% |

---
Data files: [`data/sales_forecast.csv`](data/sales_forecast.csv) ·
[`data/rfm_customer_segments.csv`](data/rfm_customer_segments.csv) ·
[`data/product_abc_classification.csv`](data/product_abc_classification.csv) ·
[`data/kpi_summary.json`](data/kpi_summary.json)
