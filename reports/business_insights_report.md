# Sales Performance Report: 2024

*Generated automatically on 15 December 2026 by `python/generate_report.py` from
`data/cleaned/ecommerce_sales_clean.csv` (49,960 rows). Findings and recommendations
are rule-based; review them before acting.*

## Headline KPIs (2024, change vs 2023)

| Total sales | Total profit | Orders | Customers | Avg order value | Profit margin |
|---:|---:|---:|---:|---:|---:|
| ₹14,75,57,134 (+13.4%) | ₹2,99,62,226 (+14.3%) | 18,487 (+10.4%) | 4,160 (+2.5%) | ₹7,982 (+2.7%) | 20.3% (+0.2 pts) |

## Key findings

- Sales grew **13.4%** versus 2023 (₹13,01,50,220 → ₹14,75,57,134); profit changed +14.3% and margin moved +0.2 points to 20.3%.
- **Electronics** is the largest category with 61.6% of sales, followed by Fashion (18.0%).
- **Maharashtra** is the top state with 14.8% of sales.
- Orders with a 31%+ discount average a 19.2% margin versus 22.4% with no discount: a **3.2-point** drop.
- The forecast for **Jan 2025** is ₹1,30,57,128 (95% range ₹1.11Cr–₹1.50Cr); the next six months total about ₹7,58,98,073, up 16.7% on the same months a year earlier.
- Unusual months flagged by the model: Oct 2022 (below expected by ₹22.95L), Sep 2023 (below expected by ₹24.82L), Oct 2024 (above expected by ₹24.06L).
- **Champions** are 26% of customers but bring 57% of revenue.
- **25** of 67 products (37%) generate 80% of revenue (Pareto class A).

## Recommendations

1. Revenue depends heavily on Electronics (62% of sales). Grow the next categories to reduce concentration risk.
2. Demand peaks in Oct (×1.47 the average month) and is weakest in Feb. Plan inventory and campaigns 4–6 weeks ahead of the peak.
3. 414 **at-risk** customers hold 12% of revenue. Launch a win-back campaign (list in `data/rfm_customer_segments.csv`).
4. Reward the 1,084 Champions with loyalty perks and referral offers.
5. Never let the 25 A-class products go out of stock; review the 21 C-class products for delisting or bundling.

## Sales forecast

![Sales forecast](figures/sales_forecast.png)

| Month | Forecast | Low (95%) | High (95%) |
|---|---:|---:|---:|
| Jan 2025 | ₹1,30,57,128 | ₹1,11,01,748 | ₹1,50,12,508 |
| Feb 2025 | ₹1,13,57,271 | ₹93,75,643 | ₹1,33,38,899 |
| Mar 2025 | ₹1,26,33,641 | ₹1,06,26,108 | ₹1,46,41,174 |
| Apr 2025 | ₹1,25,28,441 | ₹1,04,95,333 | ₹1,45,61,548 |
| May 2025 | ₹1,28,90,768 | ₹1,08,32,404 | ₹1,49,49,132 |
| Jun 2025 | ₹1,34,30,825 | ₹1,13,47,510 | ₹1,55,14,140 |

Model: seasonal trend, `(a + b·t) × seasonal index[month]`.
Backtest: refit without the last 6 months, then scored on them: MAPE **9.7%** (accuracy 90.3%).

## Customer segments (RFM)

![RFM segments](figures/rfm_segments.png)

| Segment | Customers | Revenue share | Avg spend | Recommended action |
|---|---:|---:|---:|---:|
| Champions | 1,084 | 57.2% | ₹77,817 | Reward them: loyalty perks, early access and referral offers |
| Loyal | 1,019 | 23.8% | ₹34,489 | Upsell premium products and ask for reviews |
| Promising | 459 | 1.9% | ₹6,215 | Onboarding offers that drive a second purchase |
| Needs attention | 306 | 1.3% | ₹6,248 | Personalised recommendations and time-limited offers |
| At risk | 414 | 12.2% | ₹43,626 | Win-back campaign before they churn |
| Hibernating | 878 | 3.5% | ₹5,961 | Low-cost reactivation emails only |

## Product concentration (Pareto / ABC)

![Pareto analysis](figures/pareto_products.png)

| Class | Products | Revenue share |
|---|---:|---:|
| A | 25 | 80.2% |
| B | 21 | 15.2% |
| C | 21 | 4.6% |

## Discount impact

![Discount vs margin](figures/discount_margin.png)

| Discount band | Orders | Margin (profit ÷ sales) | Sales |
|---|---:|---:|---:|
| 0% | 4,778 | 22.4% | ₹4,93,02,702 |
| 1-10% | 6,687 | 18.6% | ₹6,13,06,440 |
| 11-20% | 4,527 | 19.4% | ₹2,75,71,452 |
| 21-30% | 1,805 | 23.6% | ₹73,32,724 |
| 31%+ | 690 | 19.2% | ₹20,43,816 |

## Top categories and states

| Category | Sales | Share |
|---|---:|---:|
| Electronics | ₹9,09,52,438 | 61.6% |
| Fashion | ₹2,65,12,300 | 18.0% |
| Home & Kitchen | ₹2,18,95,348 | 14.8% |
| Sports | ₹39,17,845 | 2.7% |
| Beauty | ₹28,72,396 | 1.9% |
| Books | ₹14,06,807 | 1.0% |

| State | Sales | Share |
|---|---:|---:|
| Maharashtra | ₹2,18,76,858 | 14.8% |
| Karnataka | ₹1,87,73,438 | 12.7% |
| Delhi | ₹1,68,00,997 | 11.4% |
| Uttar Pradesh | ₹1,38,49,357 | 9.4% |
| Tamil Nadu | ₹1,24,01,962 | 8.4% |
| Telangana | ₹1,16,43,308 | 7.9% |
| Gujarat | ₹1,01,71,123 | 6.9% |
| West Bengal | ₹90,85,439 | 6.2% |

---
Data files: [`data/sales_forecast.csv`](data/sales_forecast.csv) ·
[`data/rfm_customer_segments.csv`](data/rfm_customer_segments.csv) ·
[`data/product_abc_classification.csv`](data/product_abc_classification.csv) ·
[`data/kpi_summary.json`](data/kpi_summary.json)
