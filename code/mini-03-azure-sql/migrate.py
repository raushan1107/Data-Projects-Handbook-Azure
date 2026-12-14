"""
migrate.py - move BrightPath's database from SQLite (M2) to Azure SQL Database.

Run it with:  python migrate.py
It (re)creates the schema, procedure and roles in Azure SQL, copies every row
from your M2 brightpath.db, then RECONCILES: counts and totals on both sides
must match before anyone trusts the new database.
"""

import os
import sqlite3
import sys
from datetime import date
from pathlib import Path

import azure_sql

sys.stdout.reconfigure(errors="replace")  # some Windows terminals can't print every character

# Parents before children: a batch can't arrive before its course and trainer exist
TABLES = ["students", "courses", "trainers", "batches", "enrolments"]
IDENTITY_TABLES = {"students", "trainers", "enrolments"}   # Azure SQL numbers these itself
DATE_COLUMNS = {"start_date", "enrolled_on"}               # text in SQLite, DATE in Azure SQL


def sqlite_path() -> Path:
    path = Path(os.getenv("SQLITE_PATH", "../brightpath-enrolment-db/brightpath.db"))
    if not path.is_absolute():
        path = (Path(__file__).parent / path).resolve()
    if not path.exists():
        sys.exit(f"Can't find the M2 database at {path}.\n"
                 "Run 'python build_db.py' in your M2 folder, or set SQLITE_PATH in .env.")
    return path


def read_sqlite(path: Path) -> dict[str, tuple[list[str], list[tuple]]]:
    """Every table as (column names, rows), with date text turned into real dates."""
    source = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    data = {}
    for table in TABLES:
        cur = source.execute(f"SELECT * FROM {table}")  # table names come from our own list
        columns = [d[0] for d in cur.description]
        rows = [tuple(date.fromisoformat(v) if c in DATE_COLUMNS else v for c, v in zip(columns, row))
                for row in cur.fetchall()]
        data[table] = (columns, rows)
    source.close()
    return data


def copy_rows(conn, data) -> None:
    """Insert everything in ONE transaction: the new database is complete or empty."""
    cur = conn.cursor()
    for table in TABLES:
        columns, rows = data[table]
        if table in IDENTITY_TABLES:
            # Keep the SQLite ids, so every foreign key still points at the right row
            cur.execute(f"SET IDENTITY_INSERT dbo.{table} ON")
        placeholders = ", ".join("?" for _ in columns)
        cur.executemany(f"INSERT INTO dbo.{table} ({', '.join(columns)}) VALUES ({placeholders})", rows)
        if table in IDENTITY_TABLES:
            cur.execute(f"SET IDENTITY_INSERT dbo.{table} OFF")
    cur.close()


CHECKS = {  # the same question asked of both databases
    "students":   "SELECT COUNT(*) FROM {p}students",
    "courses":    "SELECT COUNT(*) FROM {p}courses",
    "trainers":   "SELECT COUNT(*) FROM {p}trainers",
    "batches":    "SELECT COUNT(*) FROM {p}batches",
    "enrolments": "SELECT COUNT(*) FROM {p}enrolments",
    "total paid (INR)": "SELECT SUM(amount_paid_inr) FROM {p}enrolments",
    "total fees due (INR)": "SELECT SUM(due_inr) FROM {p}v_fee_due",
}


def reconcile(path: Path, conn) -> bool:
    """Compare counts and totals. Returns True if everything matches."""
    source = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    ok = True
    print(f"\n{'check':<22}{'SQLite':>10}{'Azure SQL':>12}")
    for label, sql in CHECKS.items():
        before = source.execute(sql.format(p="")).fetchone()[0]
        _, rows = azure_sql.run_query(conn, sql.format(p="dbo."))
        after = rows[0][0]
        match = before == after
        ok &= match
        print(f"{label:<22}{before:>10}{after:>12}  {'✓' if match else '✗ MISMATCH'}")
    source.close()
    return ok


def main() -> None:
    path = sqlite_path()
    data = read_sqlite(path)
    print(f"Read {sum(len(rows) for _, rows in data.values())} rows from {path.name}")

    try:
        with azure_sql.connect() as conn:  # autocommit: each DDL batch takes effect at once
            for script in ("schema.sql", "procedures.sql", "security.sql"):
                print(f"Running {script}: {azure_sql.run_script(conn, script)} batch(es)")

        with azure_sql.connect(autocommit=False) as conn:  # commits on success, rolls back on error
            copy_rows(conn, data)
        print("Copied all rows in one transaction.")

        with azure_sql.connect() as conn:
            ok = reconcile(path, conn)
    except Exception as exc:  # show the cause in plain words, not a stack trace
        sys.exit(azure_sql.friendly_error(exc) if not isinstance(exc, RuntimeError) else str(exc))

    print("\nMigration verified. ✅" if ok else "\nSomething doesn't match. Don't switch over yet. ❌")


if __name__ == "__main__":
    main()
