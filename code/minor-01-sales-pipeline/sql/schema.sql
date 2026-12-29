-- schema.sql - the tables ShopNest's daily pipeline loads into (Azure SQL Database: shopnest_dw)
-- Four schemas keep the jobs apart:
--   stg  staging: today's file, exactly as received (all text), emptied before each copy
--   dq   data quality: rows we refused, and why
--   etl  the pipeline's own log
--   dbo  the clean, trusted data that reports read
-- Safe to run again: it drops and recreates everything.

IF OBJECT_ID('etl.usp_load_orders', 'P') IS NOT NULL DROP PROCEDURE etl.usp_load_orders;
DROP TABLE IF EXISTS etl.load_log;
DROP TABLE IF EXISTS dq.rejected_orders;
DROP TABLE IF EXISTS dbo.fact_orders;
DROP TABLE IF EXISTS dbo.products;
DROP TABLE IF EXISTS stg.orders_daily;
GO

IF SCHEMA_ID('stg') IS NULL EXEC ('CREATE SCHEMA stg');
IF SCHEMA_ID('dq')  IS NULL EXEC ('CREATE SCHEMA dq');
IF SCHEMA_ID('etl') IS NULL EXEC ('CREATE SCHEMA etl');
GO

-- Staging: every column is text, so a bad value never stops the copy.
-- Checking values is the procedure's job, where we can record WHY a row is bad.
CREATE TABLE stg.orders_daily (
    stg_row_id      INT IDENTITY(1,1) NOT NULL CONSTRAINT pk_stg_orders PRIMARY KEY,
    order_id        NVARCHAR(50)  NULL,
    order_date      NVARCHAR(50)  NULL,
    customer_id     NVARCHAR(50)  NULL,
    city            NVARCHAR(100) NULL,
    product_id      NVARCHAR(50)  NULL,
    category        NVARCHAR(50)  NULL,
    quantity        NVARCHAR(50)  NULL,
    unit_price_inr  NVARCHAR(50)  NULL,
    payment_method  NVARCHAR(50)  NULL,
    status          NVARCHAR(50)  NULL,
    source_file     NVARCHAR(400) NULL      -- filled by the Copy activity ($$FILEPATH)
);

CREATE TABLE dbo.products (
    product_id      NVARCHAR(10)  NOT NULL CONSTRAINT pk_products PRIMARY KEY,
    category        NVARCHAR(50)  NOT NULL,
    list_price_inr  INT           NOT NULL
);

CREATE TABLE dbo.fact_orders (
    order_id        NVARCHAR(20)  NOT NULL CONSTRAINT pk_fact_orders PRIMARY KEY,
    order_date      DATE          NOT NULL,
    customer_id     NVARCHAR(10)  NOT NULL,
    city            NVARCHAR(100) NOT NULL,
    product_id      NVARCHAR(10)  NOT NULL CONSTRAINT fk_fact_orders_product REFERENCES dbo.products (product_id),
    quantity        INT           NOT NULL CONSTRAINT ck_fact_orders_qty CHECK (quantity > 0),
    unit_price_inr  INT           NOT NULL CONSTRAINT ck_fact_orders_price CHECK (unit_price_inr > 0),
    payment_method  NVARCHAR(50)  NOT NULL,
    status          NVARCHAR(20)  NOT NULL CONSTRAINT ck_fact_orders_status CHECK (status IN ('Delivered', 'Returned', 'Cancelled')),
    sales_inr       AS (quantity * unit_price_inr) PERSISTED,
    first_loaded_on DATE          NOT NULL,   -- the run that inserted it
    last_changed_on DATE          NOT NULL    -- the run that last updated it
);
CREATE INDEX ix_fact_orders_date ON dbo.fact_orders (order_date);

CREATE TABLE dq.rejected_orders (
    rejected_id     INT IDENTITY(1,1) NOT NULL CONSTRAINT pk_rejected PRIMARY KEY,
    run_date        DATE          NOT NULL,
    reason          NVARCHAR(100) NOT NULL,
    order_id        NVARCHAR(50)  NULL,
    order_date      NVARCHAR(50)  NULL,
    customer_id     NVARCHAR(50)  NULL,
    product_id      NVARCHAR(50)  NULL,
    quantity        NVARCHAR(50)  NULL,
    unit_price_inr  NVARCHAR(50)  NULL,
    status          NVARCHAR(50)  NULL,
    source_file     NVARCHAR(400) NULL
);

CREATE TABLE etl.load_log (
    log_id          INT IDENTITY(1,1) NOT NULL CONSTRAINT pk_load_log PRIMARY KEY,
    run_date        DATE          NOT NULL,
    pipeline_run_id NVARCHAR(100) NULL,
    rows_staged     INT           NOT NULL,
    rows_inserted   INT           NOT NULL,
    rows_updated    INT           NOT NULL,
    rows_unchanged  INT           NOT NULL,
    rows_rejected   INT           NOT NULL,
    started_at      DATETIME2(0)  NOT NULL,
    finished_at     DATETIME2(0)  NOT NULL
);
GO

-- The product list every order must match (the same catalogue as M1)
INSERT INTO dbo.products (product_id, category, list_price_inr) VALUES
 ('P001','Kitchen',899), ('P002','Kitchen',749), ('P003','Kitchen',549), ('P004','Kitchen',2199),
 ('P005','Kitchen',1149), ('P006','Kitchen',399), ('P007','Cleaning',299), ('P008','Cleaning',1299),
 ('P009','Cleaning',249), ('P010','Cleaning',599), ('P011','Bedroom',1099), ('P012','Bedroom',1499),
 ('P013','Bedroom',1399), ('P014','Bedroom',999), ('P015','Dining',2499), ('P016','Dining',1299),
 ('P017','Dining',449), ('P018','Dining',349), ('P019','Decor',1199), ('P020','Decor',699);
GO
