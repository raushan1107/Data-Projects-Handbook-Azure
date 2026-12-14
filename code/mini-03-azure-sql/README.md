# ☁️ BrightPath Enrolments on Azure SQL Database

The relational database from my previous project (SQLite), migrated to **Azure SQL Database** on the free offer, with a stored procedure, role-based permissions, keyless Microsoft Entra ID sign-in, and a Streamlit app to explore it.

![Screenshot of the app](docs/screenshot.png)

## The problem
BrightPath Institute's enrolment database lived in a file on one laptop. Admissions staff in three offices need to use it at the same time, it needs backups, and different staff should have different rights: counsellors read reports, clerks enrol students, nobody edits fees by accident.

## Features
- **Migration** from SQLite to Azure SQL in one transaction, followed by **reconciliation** of row counts and money totals on both sides
- The schema translated to **T-SQL**: `IDENTITY`, `NVARCHAR`, real `DATE` columns, named constraints
- A **stored procedure** that enrols and records payment atomically (`TRY…CATCH`, `XACT_ABORT`)
- **Roles** (DCL): `report_reader` can read everything and change nothing; `enrolment_clerk` can only run the procedure
- **Keyless sign-in** with Microsoft Entra ID: no password in code or in `.env`
- Handles the **serverless** database waking up from auto-pause

## Architecture
```
M2 brightpath.db (SQLite) ──migrate.py──> Azure SQL Database (serverless, free offer)
                                             ▲  tables · views · usp_enrol_student · roles
app.py (Streamlit) ──azure_sql.py──Entra ID token──┘
```

## Tech stack
Python 3.12 · Azure SQL Database · T-SQL · mssql-python · azure-identity · Streamlit

## Run it
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    macOS: source .venv/bin/activate
pip install -r requirements.txt
az login
cp .env.example .env        # then fill in your server and database names
python migrate.py           # needs the M2 database; prints a reconciliation table
streamlit run app.py
```

## What I learned
<!-- 3–5 bullets in your own words. Examples:
- The difference between Azure SQL Database, Managed Instance and SQL Server on a VM
- What changed between SQLite SQL and T-SQL, and what didn't
- Why a clerk can run a procedure that writes to tables they can't touch (ownership chaining)
- Why I reconciled counts and totals after the migration -->

## Next steps
<!-- Which "Take it further" idea will you add? -->

---
Built while following [Build, Ship, Get Hired: The Data Projects Handbook](https://github.com/raushan1107) by Raushan Ranjan (MCT) · [RR Skillverse](https://rrskillverse.in)
