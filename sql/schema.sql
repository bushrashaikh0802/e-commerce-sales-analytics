-- =====================================================================
-- E-commerce Sales Analytics: star schema
-- One fact table (one row per order line) and three dimensions.
-- Portable SQL: runs on SQLite (used by python/load_to_sql.py) and MySQL 8+.
-- =====================================================================

DROP TABLE IF EXISTS fact_sales;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_date;

CREATE TABLE dim_customer (
    customer_id     VARCHAR(20)  PRIMARY KEY,
    customer_name   VARCHAR(100),
    gender          VARCHAR(10),
    age             INTEGER,
    age_group       VARCHAR(10),
    city            VARCHAR(60),
    state           VARCHAR(60),
    country         VARCHAR(60)
);

CREATE TABLE dim_product (
    product_id      VARCHAR(20)  PRIMARY KEY,
    product_name    VARCHAR(120) NOT NULL,
    category        VARCHAR(60)  NOT NULL,
    sub_category    VARCHAR(60),
    brand           VARCHAR(60)
);

CREATE TABLE dim_date (
    date_key        INTEGER      PRIMARY KEY,   -- yyyymmdd
    full_date       DATE         NOT NULL,
    year            INTEGER      NOT NULL,
    quarter         VARCHAR(2)   NOT NULL,
    month           INTEGER      NOT NULL,
    month_name      VARCHAR(10)  NOT NULL,
    weekday         VARCHAR(10)  NOT NULL
);

CREATE TABLE fact_sales (
    line_id         INTEGER      PRIMARY KEY,
    order_id        VARCHAR(20)  NOT NULL,
    customer_id     VARCHAR(20)  NOT NULL REFERENCES dim_customer (customer_id),
    product_id      VARCHAR(20)  NOT NULL REFERENCES dim_product (product_id),
    order_date_key  INTEGER      NOT NULL REFERENCES dim_date (date_key),
    ship_date_key   INTEGER      REFERENCES dim_date (date_key),
    quantity        INTEGER      NOT NULL,
    unit_price      DECIMAL(12,2) NOT NULL,
    discount        DECIMAL(5,4) NOT NULL,
    sales           DECIMAL(12,2) NOT NULL,
    cost            DECIMAL(12,2) NOT NULL,
    profit          DECIMAL(12,2) NOT NULL,
    payment_method  VARCHAR(30),
    shipping_mode   VARCHAR(30),
    delivery_days   INTEGER
);

CREATE INDEX ix_fact_order_date ON fact_sales (order_date_key);
CREATE INDEX ix_fact_customer   ON fact_sales (customer_id);
CREATE INDEX ix_fact_product    ON fact_sales (product_id);
