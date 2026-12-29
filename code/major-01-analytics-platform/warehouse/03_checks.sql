-- 03_checks.sql - tests for the gold layer. The warehouse doesn't enforce keys, so we check them.
-- Every row of C1 must say 0. C2 to C4 must match expected.py.

-- name: C1 · Things that must never happen
SELECT 'orders lost between silver and gold' AS test,
       (SELECT COUNT(*) FROM shopnest_lakehouse.dbo.silver_orders) - (SELECT COUNT(*) FROM dbo.fact_sales) AS problems
UNION ALL
SELECT 'duplicate order_id in fact_sales', COUNT(*) FROM (SELECT order_id FROM dbo.fact_sales GROUP BY order_id HAVING COUNT(*) > 1) AS d
UNION ALL
SELECT 'customers without exactly one current row', COUNT(*) FROM (
    SELECT customer_id FROM dbo.dim_customer GROUP BY customer_id HAVING SUM(CAST(is_current AS INT)) <> 1) AS c
UNION ALL
SELECT 'refund bigger than the order', COUNT(*) FROM dbo.fact_sales WHERE refund_inr > gross_inr
UNION ALL
SELECT 'regions without a manager', COUNT(*) FROM dbo.dim_region AS r
WHERE NOT EXISTS (SELECT 1 FROM dbo.sec_region_manager AS m WHERE m.region = r.region);

-- name: C2 · Totals
SELECT COUNT(*) AS orders, SUM(gross_inr) AS gross_inr, SUM(refund_inr) AS refund_inr, SUM(net_inr) AS net_inr,
       SUM(CAST(is_returned AS INT)) AS returned_orders, SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END) AS cancelled_orders
FROM dbo.fact_sales;

-- name: C3 · Net sales against target, by region and month
SELECT s.year_month, s.region, s.net_inr, t.target_inr, CAST(100.0 * s.net_inr / t.target_inr AS DECIMAL(5,1)) AS pct_of_target
FROM (SELECT d.year_month, c.region, SUM(f.net_inr) AS net_inr
      FROM dbo.fact_sales AS f JOIN dbo.dim_date AS d ON d.date_key = f.date_key JOIN dbo.dim_city AS c ON c.city_key = f.city_key
      GROUP BY d.year_month, c.region) AS s
JOIN (SELECT d.year_month, g.region, g.target_inr
      FROM dbo.fact_target AS g JOIN dbo.dim_date AS d ON d.date_key = g.date_key) AS t
  ON t.year_month = s.year_month AND t.region = s.region
ORDER BY s.year_month, s.region;

-- name: C4 · Net sales by tier: the tier at the time of the order, and the tier today
SELECT v.tier, SUM(CASE WHEN v.which = 'then' THEN v.net_inr ELSE 0 END) AS tier_when_ordered,
       SUM(CASE WHEN v.which = 'now' THEN v.net_inr ELSE 0 END) AS tier_today
FROM (SELECT k.tier, 'then' AS which, f.net_inr
      FROM dbo.fact_sales AS f JOIN dbo.dim_customer AS k ON k.customer_key = f.customer_key
      UNION ALL
      SELECT n.tier, 'now', f.net_inr
      FROM dbo.fact_sales AS f JOIN dbo.dim_customer AS k ON k.customer_key = f.customer_key
      JOIN dbo.dim_customer AS n ON n.customer_id = k.customer_id AND n.is_current = 1) AS v
GROUP BY v.tier
ORDER BY v.tier;
