# 🏭 ShopNest Daily Sales Pipeline (Azure Data Factory)

A scheduled **Azure Data Factory** pipeline that picks up ShopNest's daily orders file from the data lake every morning, checks every row, keeps the bad ones aside with a reason, and loads the good ones into a sales fact table in **Azure SQL Database**. Safe to re-run, and every run is logged.

![Screenshot of a pipeline run](docs/screenshot.png)

## The problem
ShopNest's shop system drops yesterday's orders as a CSV every morning. Someone was copying it into the reporting database by hand, and the files are never perfect: duplicates, products that don't exist, impossible dates, typos in the status, and returns that arrive days after the order. Reports were wrong and nobody knew why.

## Features
- **Daily schedule** (06:30 India time) that loads *yesterday's* file, worked out from the trigger time
- **Checks first**: Get Metadata confirms the file arrived; if not, the run fails loudly with a clear message
- **Staging → MERGE**: raw text lands in a staging table, then one stored procedure validates and upserts in a single transaction
- **Rejects with reasons** (`dq.rejected_orders`): 9 rules, so a bad row never silently disappears
- **Late corrections**: returns and cancellations update the original order instead of duplicating it
- **Idempotent**: re-running a day changes nothing; every run is written to `etl.load_log`
- **No secrets**: the factory uses its managed identity for both the lake and the database

## Architecture
```
lake/bronze/shopnest/daily_orders/date=YYYY-MM-DD/orders.csv   (ADLS Gen2, from M4)
        │  Data Factory: pl_daily_orders   (trigger 06:30 IST, run_date = yesterday)
        ├─ Get Metadata: file exists? ── no ──> Fail
        └─ yes: Copy ──> stg.orders_daily ──> etl.usp_load_orders
                                               ├─> dbo.fact_orders   (MERGE)
                                               ├─> dq.rejected_orders
                                               └─> etl.load_log
```

## Tech stack
Azure Data Factory · ADLS Gen2 · Azure SQL Database · T-SQL (MERGE, TRY_CONVERT) · Python 3.12 · managed identity

## Run it
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    macOS: source .venv/bin/activate
pip install -r requirements.txt
az login
cp .env.example .env              # storage account, SQL server, database, factory name
python make_daily_files.py        # 7 days of orders, with planted problems
python expected.py                # what the pipeline SHOULD produce
python setup_db.py                # tables, procedure, and the factory's database user
python upload.py 2027-01-01       # drop day 1 in the lake, then trigger the pipeline
python check_load.py              # compare Azure SQL with expected.py
```

## What I learned
<!-- 3–5 bullets in your own words. Examples:
- Why staging tables use text columns, and where the type checks happen instead
- How MERGE makes a load safe to re-run
- What a managed identity is, and why the linked services have no passwords
- The difference between a pipeline, an activity, a dataset and a linked service -->

## Next steps
<!-- Which "Take it further" idea will you add? -->

---
Built while following [Build, Ship, Get Hired: The Data Projects Handbook](https://github.com/raushan1107) by Raushan Ranjan (MCT) · [RR Skillverse](https://rrskillverse.in)
