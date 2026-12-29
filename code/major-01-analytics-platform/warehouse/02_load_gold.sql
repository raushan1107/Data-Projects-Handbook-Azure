-- 02_load_gold.sql - fill the star schema from silver, in one transaction.
-- Three-part names read the lakehouse in place: warehouse and lakehouse share OneLake.
-- It rebuilds everything each run, which is simple and always correct at this size.
CREATE OR ALTER PROCEDURE dbo.usp_load_gold
AS
BEGIN
    SET NOCOUNT ON;
    BEGIN TRY
        BEGIN TRANSACTION;

        DELETE FROM dbo.fact_sales;
        DELETE FROM dbo.fact_target;
        DELETE FROM dbo.dim_city;
        DELETE FROM dbo.dim_region;
        DELETE FROM dbo.dim_customer;
        DELETE FROM dbo.dim_product;
        DELETE FROM dbo.dim_date;
        DELETE FROM dbo.sec_region_manager;

        -- 1. Dimensions
        INSERT INTO dbo.dim_date (date_key, date, year, month_number, month_name, year_month, weekday, is_weekend)
        SELECT date_key, date, year, month_number, month_name, year_month, weekday, is_weekend
        FROM shopnest_lakehouse.dbo.silver_calendar;

        INSERT INTO dbo.dim_product (product_key, product_id, product_name, category, list_price_inr)
        SELECT ROW_NUMBER() OVER (ORDER BY product_id), product_id, product_name, category, list_price_inr
        FROM shopnest_lakehouse.dbo.bronze_ref_products;

        INSERT INTO dbo.dim_region (region)
        SELECT DISTINCT region FROM shopnest_lakehouse.dbo.bronze_ref_cities;

        INSERT INTO dbo.dim_city (city_key, city, state, region)
        SELECT ROW_NUMBER() OVER (ORDER BY city), city, state, region
        FROM shopnest_lakehouse.dbo.bronze_ref_cities;

        -- 2. Customers, type 2: keep a snapshot only where something changed, then work out how long it was true.
        --    Name and email are left behind in silver: no report needs them.
        WITH snapshots AS (
            SELECT customer_id, tier, city, snapshot_date,
                   LAG(tier) OVER (PARTITION BY customer_id ORDER BY snapshot_date) AS previous_tier,
                   LAG(city) OVER (PARTITION BY customer_id ORDER BY snapshot_date) AS previous_city
            FROM shopnest_lakehouse.dbo.silver_customers
        ), changes AS (
            SELECT customer_id, tier, city,
                   CASE WHEN previous_tier IS NULL THEN CAST('1900-01-01' AS DATE) ELSE snapshot_date END AS valid_from
            FROM snapshots
            WHERE previous_tier IS NULL OR previous_tier <> tier OR previous_city <> city
        ), versions AS (
            SELECT customer_id, tier, city, valid_from,
                   LEAD(valid_from) OVER (PARTITION BY customer_id ORDER BY valid_from) AS next_from
            FROM changes
        )
        INSERT INTO dbo.dim_customer (customer_key, customer_id, tier, home_city, valid_from, valid_to, is_current)
        SELECT ROW_NUMBER() OVER (ORDER BY customer_id, valid_from), customer_id, tier, city, valid_from,
               COALESCE(DATEADD(DAY, -1, next_from), CAST('9999-12-31' AS DATE)),
               CASE WHEN next_from IS NULL THEN 1 ELSE 0 END
        FROM versions;

        -- 3. Facts. The customer join picks the version that was true ON THE ORDER DATE.
        INSERT INTO dbo.fact_sales (order_id, date_key, product_key, city_key, customer_key, payment_method, status,
                                    is_returned, quantity, unit_price_inr, gross_inr, refund_inr, net_inr)
        SELECT o.order_id, d.date_key, p.product_key, c.city_key, k.customer_key, o.payment_method, o.status,
               CASE WHEN r.order_id IS NULL THEN 0 ELSE 1 END,
               o.quantity, o.unit_price_inr,
               CASE WHEN o.status = 'Delivered' THEN o.quantity * o.unit_price_inr ELSE 0 END,
               COALESCE(r.refund_inr, 0),
               CASE WHEN o.status = 'Delivered' THEN o.quantity * o.unit_price_inr ELSE 0 END - COALESCE(r.refund_inr, 0)
        FROM shopnest_lakehouse.dbo.silver_orders AS o
        JOIN dbo.dim_date     AS d ON d.date = o.order_date
        JOIN dbo.dim_product  AS p ON p.product_id = o.product_id
        JOIN dbo.dim_city     AS c ON c.city = o.city
        JOIN dbo.dim_customer AS k ON k.customer_id = o.customer_id AND o.order_date BETWEEN k.valid_from AND k.valid_to
        LEFT JOIN (SELECT order_id, SUM(refund_inr) AS refund_inr
                   FROM shopnest_lakehouse.dbo.silver_returns GROUP BY order_id) AS r ON r.order_id = o.order_id;

        INSERT INTO dbo.fact_target (date_key, region, target_inr)
        SELECT YEAR(month_start) * 10000 + MONTH(month_start) * 100 + DAY(month_start), region, target_inr
        FROM shopnest_lakehouse.dbo.bronze_ref_targets;

        INSERT INTO dbo.sec_region_manager (manager_email, region)
        SELECT LOWER(manager_email), region FROM shopnest_lakehouse.dbo.bronze_ref_region_managers;

        INSERT INTO dbo.etl_load_log (loaded_at, fact_rows, net_inr)
        SELECT SYSUTCDATETIME(), COUNT(*), COALESCE(SUM(CAST(net_inr AS BIGINT)), 0) FROM dbo.fact_sales;

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;      -- yesterday's gold stays in place
        THROW;
    END CATCH
END;
