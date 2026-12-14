# 🗃️ BrightPath Enrolment Database

A relational database for a (fictional) training institute, built from the messy spreadsheet its admissions team used to keep, plus a Streamlit app to explore it with SQL.

![Screenshot of the Enrolment Database explorer](docs/screenshot.png)

## The problem
BrightPath's admissions team tracked every enrolment in one wide spreadsheet. Course names, fees, trainers and batch dates were retyped on every row, so they drifted apart: one course had two different fees, one student had two cities, and one enrolment was entered twice. Nobody could add a new course until someone enrolled in it.

## Features
- **Normalises** the flat spreadsheet into five related tables and reports every inconsistency it finds
- **Primary, foreign, unique, check and not-null constraints**, so bad data is rejected by the database itself
- **Views** for batch fill and fees due, and **indexes** on the columns used to join
- Nine named business questions in SQL (joins, GROUP BY, HAVING, LEFT JOIN, subqueries)
- A **read-only** query box, with the query plan so you can see when an index is used
- A **transaction** demo showing all-or-nothing changes

## Architecture
```
data/enrolments_flat.csv ──> db.py (normalise) ──> brightpath.db (SQLite)
                                  │                    ▲
             sql/schema.sql · sql/seed.sql             │ read-only connection
                                                       │
                              app.py (Streamlit) ── sql/queries.sql
```

## Data model
`students` 1—* `enrolments` *—1 `batches` *—1 `courses`, and `trainers` 1—* `batches`.

## Tech stack
Python 3.12 · SQLite (built into Python) · SQL · Streamlit

## Run it locally
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    macOS: source .venv/bin/activate
pip install -r requirements.txt
python build_db.py     # builds brightpath.db and lists the problems it fixed
streamlit run app.py
```

## What I learned
<!-- Write 3–5 bullets in your own words. Examples:
- What an update anomaly is, and how normalisation removes it
- The difference between a primary key and a foreign key
- Why a LEFT JOIN finds things that have no match
- What "atomic" means in ACID, from the transaction demo -->

## Next steps
<!-- Which "Take it further" idea will you add? -->

---
Built while following [Build, Ship, Get Hired: The Data Projects Handbook](https://github.com/raushan1107) by Raushan Ranjan (MCT) · [RR Skillverse](https://rrskillverse.in)
