-- checks.sql - questions to ask after the pipeline runs. Run them in the portal's Query editor.

-- name: C1 · Every pipeline run, newest first
SELECT run_date, rows_staged, rows_inserted, rows_updated, rows_unchanged, rows_rejected,
       DATEDIFF(SECOND, started_at, finished_at) AS seconds, pipeline_run_id
FROM etl.load_log
ORDER BY log_id DESC;

-- name: C2 · Why rows were refused
SELECT run_date, reason, COUNT(*) AS rows_refused
FROM dq.rejected_orders
GROUP BY run_date, reason
ORDER BY run_date, reason;

-- name: C3 · Orders and sales per day in the clean table
SELECT order_date, COUNT(*) AS orders, SUM(sales_inr) AS sales_inr,
       SUM(CASE WHEN status = 'Returned'  THEN 1 ELSE 0 END) AS returned,
       SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END) AS cancelled
FROM dbo.fact_orders
GROUP BY order_date
ORDER BY order_date;

-- name: C4 · Late corrections: orders changed by a later run than the one that loaded them
SELECT order_id, order_date, status, first_loaded_on, last_changed_on
FROM dbo.fact_orders
WHERE last_changed_on > first_loaded_on
ORDER BY last_changed_on, order_id;

-- name: C5 · The grand totals to reconcile with expected.py
SELECT COUNT(*) AS orders, SUM(sales_inr) AS sales_inr,
       (SELECT COUNT(*) FROM dq.rejected_orders) AS rejected
FROM dbo.fact_orders;
