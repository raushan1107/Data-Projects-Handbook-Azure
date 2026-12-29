# 🏬 ShopNest Analytics Platform (Microsoft Fabric)

An end-to-end analytics platform for an online store: four source systems land in a data lake and Azure SQL, a **lakehouse** cleans them (bronze → silver), a **star-schema warehouse** serves them (gold), and a **Power BI semantic model** with row-level security shows each regional manager only their own region. Orchestrated by a pipeline and kept in Git.

![Screenshot of the report](docs/screenshot.png)

## The problem
ShopNest's sales, customers, returns and targets live in four systems. Every Monday someone joins them in a spreadsheet, each region gets a slightly different number, and regional managers are emailed the whole country's figures.

## Features
- **Medallion architecture** in OneLake: bronze as received, silver cleaned by PySpark, gold as a star schema
- **OneLake shortcut** to the existing data lake: no second copy of the files
- **Quarantine with reasons**: bad orders are kept aside, never silently dropped
- **Type 2 customer dimension**: sales are reported by the loyalty tier a customer had *when they ordered*
- **Personal data stops at silver**: names and emails never reach the warehouse or the report
- **Two fact tables** (sales and targets) that share date and region dimensions
- **Dynamic row-level security** driven by a table, not by one role per manager
- **One pipeline**: copy reference data → notebook → stored procedure → refresh, with an alert on failure
- **Git integration** and a development → production deployment pipeline
- An **answer sheet** that every layer is checked against

## Architecture
```
shop system (daily CSV) ┐
CRM (monthly CSV)       ├─> ADLS Gen2 lake/bronze ──shortcut──> shopnest_lakehouse (Files)
support desk (JSON)     ┘                                          │ nb_bronze_to_silver (PySpark)
Azure SQL ref schema ─────────copy activity────> bronze_ref_* ─────┤
                                                                   ▼
                                            silver_* + quarantine (Delta)
                                                                   │ dbo.usp_load_gold (T-SQL)
                                                                   ▼
             shopnest_wh: dim_date · dim_product · dim_city · dim_region · dim_customer (type 2)
                          fact_sales · fact_target
                                                                   │ Direct Lake
                                                                   ▼
                        sm_shopnest (measures + row-level security) ──> report
```

## Tech stack
Microsoft Fabric (Lakehouse, Notebook, Warehouse, Data Factory pipeline, Git integration, deployment pipelines) · PySpark · T-SQL · DAX · Power BI · ADLS Gen2 · Azure SQL Database · Python

## Run it
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    macOS: source .venv/bin/activate
pip install -r requirements.txt
az login
cp .env.example .env          # storage account, SQL server, your Fabric email
python make_sources.py        # three months of files from three systems
python expected.py            # the answer sheet
python upload.py              # files -> the lake
python setup_reference.py     # lists -> Azure SQL
```
Then in Fabric: shortcut, pipeline, notebook, warehouse, semantic model and report, as described on the project page.

## Results
| | |
|---|---|
| Orders loaded | 9,235 of 9,288 (53 quarantined, each with a reason) |
| Net sales, January to March 2027 | ₹13,854,623 |
| Biggest finding | North fell from 107% of target in January to 89% in March |

## What I learned
<!-- 3–5 bullets in your own words. Examples:
- Why gold is a star schema and silver isn't
- What a type 2 dimension changes in the numbers (Gold-tier sales: ₹1.25M or ₹1.56M?)
- Row-level security in the semantic model vs in the database (N4)
- What Git stores for a lakehouse, and what it doesn't -->

## Next steps
<!-- Which "Take it further" idea will you add? -->

---
Built while following [Build, Ship, Get Hired: The Data Projects Handbook](https://github.com/raushan1107) by Raushan Ranjan (MCT) · [RR Skillverse](https://rrskillverse.in)
