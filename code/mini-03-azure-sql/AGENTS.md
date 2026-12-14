# Notes for AI coding assistants

Project: BrightPath enrolments on Azure SQL Database. Migrates the M2 SQLite database to Azure SQL and explores it with a Streamlit app (DP-900 relational data on Azure).

- Python 3.11+. Libraries pinned in `requirements.txt`: mssql-python (Microsoft's driver; no ODBC install needed), azure-identity, python-dotenv, streamlit.
- Authentication is Microsoft Entra ID only: `mssql_python.connect(conn_str, token_provider=DefaultAzureCredential(...))`. Never add a password or `Authentication=` to the connection string. Settings come from `.env`.
- T-SQL lives in `sql/` (schema, procedures, security, queries). Scripts use `GO` batch separators; run them with `azure_sql.run_script()`, which splits on GO.
- `azure_sql.py` holds all database logic; `app.py` is UI only; `migrate.py` copies data in one transaction and reconciles counts and totals.
- Use `?` placeholders for values. The only string-built SQL is the EXECUTE AS user name, which must be in `DEMO_USERS`.
- Typed queries in the app run through `run_as("demo_reader", ...)` (EXECUTE AS ... WITH COOKIE). Keep it that way.
- The database is serverless (free offer) and may be paused: `connect()` retries error 40613.
