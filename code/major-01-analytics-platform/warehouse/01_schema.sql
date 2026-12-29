-- 01_schema.sql - the gold layer: a star schema in the Fabric Warehouse shopnest_wh.
-- Fabric Warehouse T-SQL differs a little from Azure SQL:
--   VARCHAR, not NVARCHAR (it stores Unicode as UTF-8) · keys are added with ALTER TABLE · keys are
--   NOT ENFORCED: they tell the engine and Power BI how tables relate, but don't stop bad rows.
--   So 03_checks.sql tests what Azure SQL would have enforced for you.

DROP TABLE IF EXISTS dbo.fact_sales;
DROP TABLE IF EXISTS dbo.fact_target;
DROP TABLE IF EXISTS dbo.dim_city;
DROP TABLE IF EXISTS dbo.dim_region;
DROP TABLE IF EXISTS dbo.dim_customer;
DROP TABLE IF EXISTS dbo.dim_product;
DROP TABLE IF EXISTS dbo.dim_date;
DROP TABLE IF EXISTS dbo.sec_region_manager;
DROP TABLE IF EXISTS dbo.etl_load_log;

CREATE TABLE dbo.dim_date (
    date_key INT NOT NULL, date DATE NOT NULL, year INT NOT NULL, month_number INT NOT NULL,
    month_name VARCHAR(3) NOT NULL, year_month VARCHAR(7) NOT NULL, weekday VARCHAR(3) NOT NULL, is_weekend BIT NOT NULL
);
CREATE TABLE dbo.dim_product (
    product_key INT NOT NULL, product_id VARCHAR(10) NOT NULL, product_name VARCHAR(100) NOT NULL,
    category VARCHAR(50) NOT NULL, list_price_inr INT NOT NULL
);
CREATE TABLE dbo.dim_region (region VARCHAR(20) NOT NULL);
CREATE TABLE dbo.dim_city (
    city_key INT NOT NULL, city VARCHAR(50) NOT NULL, state VARCHAR(50) NOT NULL, region VARCHAR(20) NOT NULL
);
-- A type 2 slowly changing dimension: a customer gets a NEW row each time their tier or city changes
CREATE TABLE dbo.dim_customer (
    customer_key INT NOT NULL, customer_id VARCHAR(10) NOT NULL, tier VARCHAR(10) NOT NULL, home_city VARCHAR(50) NOT NULL,
    valid_from DATE NOT NULL, valid_to DATE NOT NULL, is_current BIT NOT NULL
);
CREATE TABLE dbo.fact_sales (                -- one row per order
    order_id VARCHAR(20) NOT NULL, date_key INT NOT NULL, product_key INT NOT NULL, city_key INT NOT NULL,
    customer_key INT NOT NULL, payment_method VARCHAR(50) NOT NULL, status VARCHAR(20) NOT NULL, is_returned BIT NOT NULL,
    quantity INT NOT NULL, unit_price_inr INT NOT NULL, gross_inr INT NOT NULL, refund_inr INT NOT NULL, net_inr INT NOT NULL
);
CREATE TABLE dbo.fact_target (date_key INT NOT NULL, region VARCHAR(20) NOT NULL, target_inr INT NOT NULL);
CREATE TABLE dbo.sec_region_manager (manager_email VARCHAR(200) NOT NULL, region VARCHAR(20) NOT NULL);
CREATE TABLE dbo.etl_load_log (loaded_at DATETIME2(6) NOT NULL, fact_rows INT NOT NULL, net_inr BIGINT NOT NULL);

ALTER TABLE dbo.dim_date     ADD CONSTRAINT pk_dim_date     PRIMARY KEY NONCLUSTERED (date_key)     NOT ENFORCED;
ALTER TABLE dbo.dim_product  ADD CONSTRAINT pk_dim_product  PRIMARY KEY NONCLUSTERED (product_key)  NOT ENFORCED;
ALTER TABLE dbo.dim_region   ADD CONSTRAINT pk_dim_region   PRIMARY KEY NONCLUSTERED (region)       NOT ENFORCED;
ALTER TABLE dbo.dim_city     ADD CONSTRAINT pk_dim_city     PRIMARY KEY NONCLUSTERED (city_key)     NOT ENFORCED;
ALTER TABLE dbo.dim_customer ADD CONSTRAINT pk_dim_customer PRIMARY KEY NONCLUSTERED (customer_key) NOT ENFORCED;
ALTER TABLE dbo.fact_sales   ADD CONSTRAINT pk_fact_sales   PRIMARY KEY NONCLUSTERED (order_id)     NOT ENFORCED;
ALTER TABLE dbo.fact_sales   ADD CONSTRAINT fk_sales_date     FOREIGN KEY (date_key)     REFERENCES dbo.dim_date (date_key)         NOT ENFORCED;
ALTER TABLE dbo.fact_sales   ADD CONSTRAINT fk_sales_product  FOREIGN KEY (product_key)  REFERENCES dbo.dim_product (product_key)   NOT ENFORCED;
ALTER TABLE dbo.fact_sales   ADD CONSTRAINT fk_sales_city     FOREIGN KEY (city_key)     REFERENCES dbo.dim_city (city_key)         NOT ENFORCED;
ALTER TABLE dbo.fact_sales   ADD CONSTRAINT fk_sales_customer FOREIGN KEY (customer_key) REFERENCES dbo.dim_customer (customer_key) NOT ENFORCED;
ALTER TABLE dbo.dim_city     ADD CONSTRAINT fk_city_region    FOREIGN KEY (region)       REFERENCES dbo.dim_region (region)         NOT ENFORCED;
