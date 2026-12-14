# Notes for AI coding assistants

Project: BrightPath Enrolment Database, a SQLite database built from a flat spreadsheet, with a Streamlit explorer (DP-900 relational concepts).

- Python 3.11+. Only dependency: streamlit (pinned in `requirements.txt`). Use the built-in `sqlite3` and `csv` modules; no ORM.
- All SQL lives in `sql/`: `schema.sql` (DDL, views, indexes), `seed.sql` (extra rows), `queries.sql` (named queries, each starting with `-- name:`).
- `db.py` holds all database logic. `app.py` is UI only. Keep it that way.
- Always use `?` or `:name` placeholders for values. Never build SQL with f-strings from user input.
- The query box must use `connect_read_only()` (SQLite `mode=ro`). Every read-write connection must run `PRAGMA foreign_keys = ON`.
- `brightpath.db` is generated and git-ignored. Rebuild with `python build_db.py`.
- Keep SQL portable where possible: project M3 moves this schema to Azure SQL Database (T-SQL).
