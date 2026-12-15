-- =====================================================================
-- E-commerce Sales Analytics: business questions in SQL
-- Each query starts with "-- name: <id>" so python/load_to_sql.py can run
-- and export them one by one. Uses CTEs and window functions
-- (SQLite 3.25+ / MySQL 8+).
-- =====================================================================

-- name: kpi_by_year
-- Q1. Yearly KPIs with year-over-year growth (LAG).
WITH y AS (
    SELECT d.year,
           SUM(f.sales)                   AS sales,
           SUM(f.profit)                  AS profit,
           COUNT(DISTINCT f.order_id)     AS orders,
           COUNT(DISTINCT f.customer_id)  AS customers
    FROM fact_sales f
    JOIN dim_date d ON d.date_key = f.order_date_key
    GROUP BY d.year
)
SELECT year,
       ROUND(sales, 2)                                          AS sales,
       ROUND(profit, 2)                                         AS profit,
       orders,
       customers,
       ROUND(sales / orders, 2)                                 AS avg_order_value,
       ROUND(100.0 * profit / sales, 2)                         AS margin_pct,
       ROUND(100.0 * (sales - LAG(sales) OVER (ORDER BY year))
             / LAG(sales) OVER (ORDER BY year), 2)              AS sales_yoy_pct
FROM y
ORDER BY year;

-- name: monthly_trend
-- Q2. Monthly revenue with a 3-month moving average and a running total per year.
WITH m AS (
    SELECT d.year, d.month, SUM(f.sales) AS sales
    FROM fact_sales f
    JOIN dim_date d ON d.date_key = f.order_date_key
    GROUP BY d.year, d.month
)
SELECT year, month,
       ROUND(sales, 2) AS sales,
       ROUND(AVG(sales) OVER (ORDER BY year, month
                              ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS moving_avg_3m,
       ROUND(SUM(sales) OVER (PARTITION BY year ORDER BY month), 2)         AS ytd_sales
FROM m
ORDER BY year, month;

-- name: top3_products_per_category
-- Q3. Best three products in every category (ROW_NUMBER).
WITH p AS (
    SELECT pr.category, pr.product_name, SUM(f.sales) AS sales, SUM(f.quantity) AS units
    FROM fact_sales f
    JOIN dim_product pr ON pr.product_id = f.product_id
    GROUP BY pr.category, pr.product_name
), ranked AS (
    SELECT p.*, ROW_NUMBER() OVER (PARTITION BY category ORDER BY sales DESC) AS rn
    FROM p
)
SELECT category, rn AS rank_in_category, product_name, ROUND(sales, 2) AS sales, units
FROM ranked
WHERE rn <= 3
ORDER BY category, rn;

-- name: category_profitability
-- Q4. Revenue, profit, margin and share of total per category.
SELECT pr.category,
       ROUND(SUM(f.sales), 2)                                        AS sales,
       ROUND(SUM(f.profit), 2)                                       AS profit,
       ROUND(100.0 * SUM(f.profit) / SUM(f.sales), 2)                AS margin_pct,
       ROUND(100.0 * SUM(f.sales) / SUM(SUM(f.sales)) OVER (), 2)    AS share_of_sales_pct
FROM fact_sales f
JOIN dim_product pr ON pr.product_id = f.product_id
GROUP BY pr.category
ORDER BY sales DESC;

-- name: state_ranking
-- Q5. States ranked by revenue (RANK) with their share of total.
SELECT c.state,
       ROUND(SUM(f.sales), 2)                                        AS sales,
       COUNT(DISTINCT f.order_id)                                    AS orders,
       RANK() OVER (ORDER BY SUM(f.sales) DESC)                      AS sales_rank,
       ROUND(100.0 * SUM(f.sales) / SUM(SUM(f.sales)) OVER (), 2)    AS share_pct
FROM fact_sales f
JOIN dim_customer c ON c.customer_id = f.customer_id
GROUP BY c.state
ORDER BY sales_rank;

-- name: customer_rfm
-- Q6. RFM base table with NTILE(5) scores for the latest year (top 25 by spend).
WITH latest AS (SELECT MAX(year) AS y FROM dim_date
                WHERE date_key IN (SELECT order_date_key FROM fact_sales)),
base AS (
    SELECT f.customer_id,
           MAX(d.year * 12 + d.month)        AS last_month_key,
           COUNT(DISTINCT f.order_id)        AS frequency,
           SUM(f.sales)                      AS monetary
    FROM fact_sales f
    JOIN dim_date d ON d.date_key = f.order_date_key
    WHERE d.year = (SELECT y FROM latest)
    GROUP BY f.customer_id
), scored AS (
    SELECT customer_id,
           (SELECT MAX(last_month_key) FROM base) - last_month_key AS recency_months,
           frequency, monetary,
           NTILE(5) OVER (ORDER BY last_month_key ASC)  AS r_score,
           NTILE(5) OVER (ORDER BY frequency ASC)       AS f_score,
           NTILE(5) OVER (ORDER BY monetary ASC)        AS m_score
    FROM base
)
SELECT customer_id, recency_months, frequency, ROUND(monetary, 2) AS monetary,
       r_score, f_score, m_score,
       CASE WHEN r_score >= 4 AND (f_score + m_score) / 2.0 >= 4 THEN 'Champions'
            WHEN r_score >= 3 AND (f_score + m_score) / 2.0 >= 3 THEN 'Loyal'
            WHEN r_score >= 4                                    THEN 'Promising'
            WHEN r_score <= 2 AND (f_score + m_score) / 2.0 >= 3 THEN 'At risk'
            WHEN r_score <= 2                                    THEN 'Hibernating'
            ELSE 'Needs attention' END                           AS segment
FROM scored
ORDER BY monetary DESC
LIMIT 25;

-- name: repeat_purchase_rate
-- Q7. Share of customers who ordered more than once, per year.
WITH c AS (
    SELECT d.year, f.customer_id, COUNT(DISTINCT f.order_id) AS orders
    FROM fact_sales f
    JOIN dim_date d ON d.date_key = f.order_date_key
    GROUP BY d.year, f.customer_id
)
SELECT year,
       COUNT(*)                                                     AS customers,
       SUM(CASE WHEN orders > 1 THEN 1 ELSE 0 END)                  AS repeat_customers,
       ROUND(100.0 * SUM(CASE WHEN orders > 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct,
       ROUND(AVG(orders), 2)                                        AS avg_orders_per_customer
FROM c
GROUP BY year
ORDER BY year;

-- name: cohort_retention
-- Q8. Customer cohorts by first-purchase year: how many are still active in later years.
WITH first_year AS (
    SELECT f.customer_id, MIN(d.year) AS cohort
    FROM fact_sales f JOIN dim_date d ON d.date_key = f.order_date_key
    GROUP BY f.customer_id
), activity AS (
    SELECT DISTINCT f.customer_id, d.year
    FROM fact_sales f JOIN dim_date d ON d.date_key = f.order_date_key
)
SELECT fy.cohort,
       a.year                                                        AS active_year,
       COUNT(*)                                                      AS active_customers,
       ROUND(100.0 * COUNT(*) / MAX(COUNT(*)) OVER (PARTITION BY fy.cohort), 2) AS retention_pct
FROM first_year fy
JOIN activity a ON a.customer_id = fy.customer_id
GROUP BY fy.cohort, a.year
ORDER BY fy.cohort, a.year;

-- name: discount_impact
-- Q9. Profit margin (total profit / total sales) by discount band.
SELECT CASE WHEN discount = 0     THEN '0%'
            WHEN discount <= 0.10 THEN '1-10%'
            WHEN discount <= 0.20 THEN '11-20%'
            WHEN discount <= 0.30 THEN '21-30%'
            ELSE '31%+' END                                  AS discount_band,
       COUNT(*)                                              AS order_lines,
       ROUND(100.0 * SUM(profit) / SUM(sales), 2)             AS avg_margin_pct,
       ROUND(SUM(sales), 2)                                  AS sales
FROM fact_sales
WHERE sales <> 0
GROUP BY 1
ORDER BY MIN(discount);

-- name: shipping_performance
-- Q10. Orders, value, delivery time and margin by shipping mode.
SELECT shipping_mode,
       COUNT(DISTINCT order_id)                              AS orders,
       ROUND(SUM(sales), 2)                                  AS sales,
       ROUND(SUM(sales) / COUNT(DISTINCT order_id), 2)       AS avg_order_value,
       ROUND(AVG(delivery_days), 2)                          AS avg_delivery_days,
       ROUND(100.0 * SUM(profit) / SUM(sales), 2)            AS margin_pct
FROM fact_sales
GROUP BY shipping_mode
ORDER BY orders DESC;

-- name: product_pareto
-- Q11. Pareto / ABC classification with a cumulative revenue share.
WITH p AS (
    SELECT pr.product_name, SUM(f.sales) AS sales
    FROM fact_sales f JOIN dim_product pr ON pr.product_id = f.product_id
    GROUP BY pr.product_name
), c AS (
    SELECT product_name, sales,
           100.0 * SUM(sales) OVER (ORDER BY sales DESC ROWS UNBOUNDED PRECEDING) / SUM(sales) OVER () AS cum_pct,
           100.0 * (SUM(sales) OVER (ORDER BY sales DESC ROWS UNBOUNDED PRECEDING) - sales) / SUM(sales) OVER () AS prev_pct
    FROM p
)
SELECT product_name, ROUND(sales, 2) AS sales, ROUND(cum_pct, 2) AS cumulative_pct,
       CASE WHEN prev_pct < 80 THEN 'A' WHEN prev_pct < 95 THEN 'B' ELSE 'C' END AS abc_class
FROM c
ORDER BY sales DESC;
