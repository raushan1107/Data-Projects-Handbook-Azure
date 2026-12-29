# Notes for AI coding assistants

Project: ShopNest Analytics Platform in Microsoft Fabric. ADLS Gen2 + Azure SQL sources -> lakehouse (bronze, silver; PySpark) -> warehouse star schema (gold; T-SQL) -> Direct Lake semantic model with row-level security -> Power BI report. Orchestrated by a Fabric pipeline, versioned with Fabric Git integration.

- Laptop side: Python 3.11+, `make_sources.py` (seed 2027), `expected.py` (pandas answer sheet), `upload.py`, `setup_reference.py`, `db.py` (same helper as N1). Entra ID only: no keys, no passwords.
- `sql/reference.sql` is the single source of products, cities, managers and targets. `expected.py` parses it, so keep one `INSERT INTO ref.<table> (...) VALUES ...;` per table and no commas or brackets inside values.
- The rules exist twice: notebook + `usp_load_gold`, and `expected.py`. Change both together, then compare.
- `notebooks/bronze_to_silver.py`: cells are separated by `# ---- CELL n:` lines. `spark` and `display` come from Fabric. Write tables only through `save()`.
- Warehouse T-SQL is Fabric's dialect: VARCHAR not NVARCHAR, DATETIME2(6), no IDENTITY needed, keys added with ALTER TABLE ... NOT ENFORCED, no recursive CTEs. Constraints aren't enforced, so any new rule needs a test in `warehouse/03_checks.sql`.
- Item names must stay the same in the development and production workspaces: the procedure uses three-part names (`shopnest_lakehouse.dbo...`).
- Do not bring customer names or emails into the warehouse or the semantic model.
- `dim_customer` is type 2: join facts on customer_id AND the order date between valid_from and valid_to.
- All people are fictional (example.com emails).
