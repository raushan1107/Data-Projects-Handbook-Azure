# Notes for AI coding assistants

Project: BrightPath Student Lakehouse in Microsoft Fabric. Raw exports land in a lakehouse (bronze), a PySpark notebook cleans them into Delta tables (silver) and builds reporting tables (gold); the SQL analytics endpoint and a Fabric Warehouse query them with T-SQL (DP-900 analytics: lakehouse, medallion architecture, Spark, warehouse).

- Python 3.11+ on the laptop: `make_history.py` (generates data/bronze, seed 2027) and `expected.py` (pandas answer sheet). Only pandas is needed locally.
- `notebooks/bronze_to_gold.py` runs in a Fabric notebook where `spark` and `display` already exist. Cells are separated by `# ---- CELL n:` lines; keep that format (the page and tests rely on it).
- Write tables with `.write.format("delta").mode("overwrite").saveAsTable("<layer>_<name>")`. Use flat names (silver_students, gold_student_progress) so they work whether or not the lakehouse has schemas enabled.
- The cleaning and risk rules exist twice: in the notebook and in `expected.py`. Change both together. Decide `at_risk` BEFORE rounding percentages; Spark's round() is half-up, which `expected.round_half_up` copies.
- The SQL analytics endpoint is read-only for data (`sql/endpoint_queries.sql`); writes belong in the warehouse (`sql/warehouse.sql`), which uses Fabric Warehouse T-SQL: VARCHAR not NVARCHAR, CTAS allowed, three-part names to read the lakehouse.
- All people are fictional (example.com emails).
