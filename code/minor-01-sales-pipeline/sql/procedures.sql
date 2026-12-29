-- procedures.sql - the "T" in ELT: check, clean and merge one day's staged orders.
-- Data Factory's Copy activity loads the raw file into stg.orders_daily (Extract + Load);
-- its Stored Procedure activity then calls this procedure (Transform), inside the database.

CREATE OR ALTER PROCEDURE etl.usp_load_orders
    @run_date        DATE,
    @pipeline_run_id NVARCHAR(100) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @started DATETIME2(0) = SYSUTCDATETIME();
    DECLARE @staged INT = (SELECT COUNT(*) FROM stg.orders_daily);
    DECLARE @actions TABLE (action NVARCHAR(10));

    -- 1. Give every staged row a verdict: the FIRST rule it breaks, or NULL if it is fine.
    WITH numbered AS (
        SELECT s.*,
               ROW_NUMBER() OVER (PARTITION BY s.order_id ORDER BY s.stg_row_id) AS copy_no,
               TRY_CONVERT(DATE, s.order_date, 23)  AS order_date_d,     -- style 23 = yyyy-mm-dd
               TRY_CONVERT(INT, s.quantity)         AS quantity_i,
               TRY_CONVERT(INT, s.unit_price_inr)   AS price_i
        FROM stg.orders_daily AS s
    )
    SELECT n.*,
           CASE
               WHEN NULLIF(TRIM(n.order_id), '') IS NULL                 THEN 'missing order_id'
               WHEN n.copy_no > 1                                        THEN 'duplicate in file'
               WHEN n.order_date_d IS NULL                               THEN 'bad order_date'
               WHEN n.order_date_d > @run_date                           THEN 'order_date in the future'
               WHEN NULLIF(TRIM(n.customer_id), '') IS NULL              THEN 'missing customer_id'
               WHEN NOT EXISTS (SELECT 1 FROM dbo.products AS p
                                WHERE p.product_id = n.product_id)       THEN 'unknown product_id'
               WHEN n.quantity_i IS NULL OR n.quantity_i <= 0            THEN 'bad quantity'
               WHEN n.price_i IS NULL OR n.price_i <= 0                  THEN 'bad price'
               WHEN LOWER(TRIM(n.status)) NOT IN ('delivered', 'returned', 'cancelled')
                                                                         THEN 'unknown status'
           END AS reason
    INTO #checked
    FROM numbered AS n;

    BEGIN TRANSACTION;

        -- 2. Keep the refused rows, with the reason, for someone to look at.
        --    A re-run of the same day replaces that day's list instead of adding a second copy.
        DELETE FROM dq.rejected_orders WHERE run_date = @run_date;
        INSERT INTO dq.rejected_orders (run_date, reason, order_id, order_date, customer_id,
                                        product_id, quantity, unit_price_inr, status, source_file)
        SELECT @run_date, reason, order_id, order_date, customer_id,
               product_id, quantity, unit_price_inr, status, source_file
        FROM #checked
        WHERE reason IS NOT NULL;

        -- 3. Upsert the good rows. New order: insert. Known order that changed
        --    (a return or cancellation arriving later): update. Same as before: nothing.
        MERGE dbo.fact_orders AS t
        USING (
            SELECT TRIM(order_id) AS order_id, order_date_d AS order_date, TRIM(customer_id) AS customer_id,
                   TRIM(city) AS city, product_id, quantity_i AS quantity, price_i AS unit_price_inr,
                   TRIM(payment_method) AS payment_method,
                   UPPER(LEFT(TRIM(status), 1)) + LOWER(SUBSTRING(TRIM(status), 2, 20)) AS status   -- 'RETURNED' -> 'Returned'
            FROM #checked
            WHERE reason IS NULL
        ) AS s
        ON t.order_id = s.order_id
        WHEN MATCHED AND (t.status <> s.status OR t.quantity <> s.quantity
                          OR t.unit_price_inr <> s.unit_price_inr OR t.payment_method <> s.payment_method) THEN
            UPDATE SET status = s.status, quantity = s.quantity, unit_price_inr = s.unit_price_inr,
                       payment_method = s.payment_method, last_changed_on = @run_date
        WHEN NOT MATCHED BY TARGET THEN
            INSERT (order_id, order_date, customer_id, city, product_id, quantity, unit_price_inr,
                    payment_method, status, first_loaded_on, last_changed_on)
            VALUES (s.order_id, s.order_date, s.customer_id, s.city, s.product_id, s.quantity, s.unit_price_inr,
                    s.payment_method, s.status, @run_date, @run_date)
        OUTPUT $action INTO @actions;

        -- 4. Write down what happened, so Monitor and reports can trust the numbers.
        DECLARE @inserted INT = (SELECT COUNT(*) FROM @actions WHERE action = 'INSERT');
        DECLARE @updated  INT = (SELECT COUNT(*) FROM @actions WHERE action = 'UPDATE');
        DECLARE @rejected INT = (SELECT COUNT(*) FROM #checked WHERE reason IS NOT NULL);

        INSERT INTO etl.load_log (run_date, pipeline_run_id, rows_staged, rows_inserted, rows_updated,
                                  rows_unchanged, rows_rejected, started_at, finished_at)
        VALUES (@run_date, @pipeline_run_id, @staged, @inserted, @updated,
                @staged - @rejected - @inserted - @updated, @rejected, @started, SYSUTCDATETIME());

    COMMIT TRANSACTION;
END;
GO
