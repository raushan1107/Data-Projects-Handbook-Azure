# Notes for AI coding assistants

Project: ShopNest daily sales pipeline. Azure Data Factory copies each day's orders CSV from the Data Lake (bronze) into a staging table in Azure SQL, then a stored procedure checks the rows, rejects bad ones with a reason and MERGEs the good ones into a fact table (DP-900 batch ingestion and ETL/ELT).

- Python 3.11+. Libraries pinned in `requirements.txt`: azure-storage-blob, azure-identity, mssql-python, python-dotenv.
- No passwords or keys anywhere. Python signs in with `DefaultAzureCredential` (az login). The factory reaches the lake and the database with its system-assigned managed identity (linked services have no credentials).
- Pipeline definitions live in `pipeline/` as Data Factory JSON (linkedService, dataset, pipeline, trigger). Keep names consistent across files: `ls_adls_lake`, `ls_sql_shopnest`, `ds_daily_orders_csv`, `ds_stg_orders`, `pl_daily_orders`, `tr_daily_0630`.
- T-SQL lives in `sql/` with `GO` separators; `db.run_script()` splits on GO. The load logic is ONLY in `etl.usp_load_orders`: the rule order there must match `reason_for()` in `expected.py`.
- `expected.py` is the answer sheet (pure Python). If you change a rule, change it in both places and rerun `python expected.py`.
- The procedure must stay idempotent: running the same day twice changes nothing (rows count as unchanged).
- Staging columns are all NVARCHAR on purpose: bad values must land so they can be rejected with a reason, not crash the Copy activity.
- `setup_db.py` puts the factory name into SQL text, so it validates `ADF_NAME` with a strict regex first. Keep that check.
