# 🏞️ BrightPath Student Lakehouse (Microsoft Fabric)

Three months of BrightPath class records turned into a **lakehouse** in **Microsoft Fabric**: raw exports kept as received (bronze), cleaned into Delta tables with **PySpark** (silver), and shaped into tables that answer "which students need help?" (gold), queried with T-SQL through the **SQL analytics endpoint** and a **Fabric Warehouse**.

![Screenshot of the lakehouse](docs/screenshot.png)

## The problem
BrightPath's attendance, assessments and student lists live in different systems, each exported in its own format (CSV, JSON lines with nested fields), with duplicates, six spellings of "present", and impossible scores. Counsellors find out a student was struggling only when the student drops out.

## Features
- **Medallion architecture**: bronze files → silver Delta tables → gold reporting tables, all in OneLake
- **PySpark** cleaning: trimming and casing, de-duplication, flag normalisation, orphan removal, flattening nested JSON, "latest resubmission wins" with a window function
- A **risk flag** per student (attendance below 75% or average score below 50%) with the reason
- **Delta time travel**: every overwrite is a new table version
- **SQL analytics endpoint** for read-only T-SQL and views, no data copied
- A **Fabric Warehouse** for writes: an intervention plan filled by a cross-database query, plus CTAS
- An **answer sheet** in pandas that the notebook's numbers must match

## Architecture
```
make_history.py ──upload──> Lakehouse Files/bronze/brightpath/   (CSV + JSON lines, as received)
                                 │  notebook: bronze_to_gold (PySpark)
                                 ▼
                 Tables: silver_students · silver_attendance · silver_assessments · silver_courses
                         gold_attendance_monthly · gold_student_progress        (Delta, in OneLake)
                                 │
            SQL analytics endpoint (read-only T-SQL, views) ── Warehouse brightpath_wh (T-SQL writes)
```

## Tech stack
Microsoft Fabric (Lakehouse, Notebooks, SQL analytics endpoint, Warehouse) · PySpark · Delta Lake · T-SQL · pandas

## Run it
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    macOS: source .venv/bin/activate
pip install -r requirements.txt
python make_history.py     # data/bronze/
python expected.py         # the numbers the notebook should produce
```
Then in Fabric: upload `data/bronze` to the lakehouse's `Files/bronze/brightpath`, run the notebook, and run the queries in `sql/`.

## What I learned
<!-- 3–5 bullets in your own words. Examples:
- Lakehouse vs warehouse: when each one fits
- Why bronze keeps the data exactly as received
- What Delta adds to plain Parquet files (transactions, history)
- Why the SQL analytics endpoint is read-only -->

## Next steps
<!-- Which "Take it further" idea will you add? -->

---
Built while following [Build, Ship, Get Hired: The Data Projects Handbook](https://github.com/raushan1107) by Raushan Ranjan (MCT) · [RR Skillverse](https://rrskillverse.in)
