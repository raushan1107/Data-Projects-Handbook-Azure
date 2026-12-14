"""
db.py - build and query BrightPath's enrolment database.

This file knows SQL and the database. It knows nothing about the web page,
so you can run it from the terminal, from a notebook or from app.py.

What this file teaches (DP-900, "Relational data"):
  1. Normalisation: turning one flat spreadsheet into related tables
  2. Keys and constraints: primary, foreign, unique and check
  3. DDL (create), DML (insert), DQL (select), views and indexes
  4. Transactions: all-or-nothing changes (the A in ACID)
"""

import csv
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent
DB_PATH = HERE / "brightpath.db"
FLAT_CSV = HERE / "data" / "enrolments_flat.csv"
SQL_DIR = HERE / "sql"


# ---------------------------------------------------------------------------
# 1. Connections: one that can write (for building), one that can only read
# ---------------------------------------------------------------------------
def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """A normal read-write connection, with foreign keys switched on."""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")  # off by default in SQLite, so every connection must ask
    return conn


def connect_read_only(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """A connection that cannot change anything. The query box in the app uses this.

    'mode=ro' asks SQLite itself to refuse writes, which is safer than trying to
    spot dangerous words like DELETE in the user's text.
    """
    return sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)


# ---------------------------------------------------------------------------
# 2. Read the messy spreadsheet and split it into tables (normalisation)
# ---------------------------------------------------------------------------
def read_flat_rows(path: Path = FLAT_CSV) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def normalise(rows: list[dict]) -> tuple[dict, list[str]]:
    """Split flat rows into students, courses, trainers, batches and enrolments.

    Returns (tables, problems). 'problems' lists every inconsistency we found:
    exactly the 'update anomalies' that normalisation exists to prevent.
    """
    problems = []
    rows = sorted(rows, key=lambda r: r["enrolled_on"])  # oldest first, so "latest" wins below

    # --- students: one per email (cleaned), latest city wins -----------------
    students, cities = {}, defaultdict(set)
    for r in rows:
        email = r["student_email"].strip().lower()
        if email != r["student_email"]:
            problems.append(f"Cleaned email '{r['student_email']}' → '{email}' ({r['enrolment_ref']})")
        students[email] = {"full_name": r["student_name"].strip(), "email": email,
                           "city": r["student_city"].strip()}
        cities[email].add(r["student_city"].strip())
    for email, seen in cities.items():
        if len(seen) > 1:
            problems.append(f"{email} has {len(seen)} cities {sorted(seen)}: kept the latest, "
                            f"'{students[email]['city']}'")

    # --- courses: one per code; if fees disagree, keep the most common --------
    fees, courses = defaultdict(Counter), {}
    for r in rows:
        fees[r["course_code"]][int(r["course_fee_inr"])] += 1
        courses[r["course_code"]] = {"course_code": r["course_code"], "course_name": r["course_name"],
                                     "duration_weeks": int(r["course_weeks"])}
    for code, counter in fees.items():
        fee, _ = counter.most_common(1)[0]
        courses[code]["fee_inr"] = fee
        if len(counter) > 1:
            problems.append(f"{code} has {len(counter)} different fees {sorted(counter)}: "
                            f"kept the most common, {fee}")

    # --- trainers and batches --------------------------------------------------
    trainer_names = sorted({r["trainer_name"].strip() for r in rows})
    trainers = {name: i for i, name in enumerate(trainer_names, start=1)}
    batches = {}
    for r in rows:
        batches[r["batch_code"]] = {"batch_code": r["batch_code"], "course_code": r["course_code"],
                                    "trainer_id": trainers[r["trainer_name"].strip()],
                                    "start_date": r["batch_start"], "mode": r["batch_mode"]}

    # --- enrolments: one per (student, batch); duplicates are reported --------
    enrolments, seen = [], set()
    for r in rows:
        key = (r["student_email"].strip().lower(), r["batch_code"])
        if key in seen:
            problems.append(f"Duplicate enrolment skipped: {key[0]} in {key[1]} ({r['enrolment_ref']})")
            continue
        seen.add(key)
        enrolments.append({"email": key[0], "batch_code": r["batch_code"], "enrolled_on": r["enrolled_on"],
                           "amount_paid_inr": int(r["amount_paid_inr"]), "status": r["status"]})

    tables = {"students": list(students.values()), "courses": list(courses.values()),
              "trainers": [{"trainer_id": i, "full_name": n} for n, i in trainers.items()],
              "batches": list(batches.values()), "enrolments": enrolments}
    return tables, problems


# ---------------------------------------------------------------------------
# 3. Build the database: schema (DDL) -> spreadsheet data (DML) -> seed (DML)
# ---------------------------------------------------------------------------
def build_database(db_path: Path = DB_PATH) -> dict:
    """Create a fresh database file and fill it. Returns row counts and problems."""
    tables, problems = normalise(read_flat_rows())
    conn = connect(db_path)
    try:
        conn.executescript((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
        with conn:  # one transaction: either every row goes in, or none does
            conn.executemany("INSERT INTO students (full_name, email, city) VALUES (:full_name, :email, :city)",
                             tables["students"])
            conn.executemany("INSERT INTO courses VALUES (:course_code, :course_name, :duration_weeks, :fee_inr)",
                             tables["courses"])
            conn.executemany("INSERT INTO trainers VALUES (:trainer_id, :full_name)", tables["trainers"])
            conn.executemany("INSERT INTO batches VALUES (:batch_code, :course_code, :trainer_id, "
                             ":start_date, :mode)", tables["batches"])
            # Look up each student's new id by email: the spreadsheet never had ids
            conn.executemany(
                "INSERT INTO enrolments (student_id, batch_code, enrolled_on, amount_paid_inr, status) "
                "SELECT student_id, :batch_code, :enrolled_on, :amount_paid_inr, :status "
                "FROM students WHERE email = :email", tables["enrolments"])
        conn.executescript((SQL_DIR / "seed.sql").read_text(encoding="utf-8"))
        counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ("students", "courses", "trainers", "batches", "enrolments")}
    finally:
        conn.close()
    return {"counts": counts, "problems": problems}


# ---------------------------------------------------------------------------
# 4. Named queries from queries.sql, and running any SELECT safely
# ---------------------------------------------------------------------------
def load_queries() -> dict[str, str]:
    """Split queries.sql on its '-- name:' lines into {title: sql}."""
    text = (SQL_DIR / "queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"^-- name:\s*(.+)$", text, flags=re.M)
    # parts = [header, title1, sql1, title2, sql2, ...]
    return {title.strip(): sql.strip() for title, sql in zip(parts[1::2], parts[2::2])}


def run_query(sql: str, params: tuple = (), db_path: Path = DB_PATH) -> tuple[list[str], list[tuple]]:
    """Run ONE statement on a read-only connection. Returns (column names, rows).

    params fills the ? placeholders in sql. Never paste user input into SQL text
    yourself: placeholders stop SQL injection.
    """
    conn = connect_read_only(db_path)
    try:
        cur = conn.execute(sql, params)
        columns = [d[0] for d in cur.description] if cur.description else []
        return columns, cur.fetchall()
    finally:
        conn.close()


def query_plan(sql: str, db_path: Path = DB_PATH) -> list[str]:
    """Ask SQLite HOW it would run a query: does it SCAN every row or SEARCH an index?"""
    conn = connect_read_only(db_path)
    try:
        return [row[-1] for row in conn.execute("EXPLAIN QUERY PLAN " + sql)]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 5. Constraints and transactions: watch the database protect itself
# ---------------------------------------------------------------------------
BAD_INSERTS = {
    "Same email twice (UNIQUE)":
        "INSERT INTO students (full_name, email, city) VALUES ('Copy Cat', 'riya.kapoor@example.com', 'Delhi')",
    "Batch for a course that doesn't exist (FOREIGN KEY)":
        "INSERT INTO batches VALUES ('XX-999-JAN', 'XX-999', 1, '2027-01-01', 'Online')",
    "Negative fee (CHECK)":
        "INSERT INTO courses VALUES ('NEG-1', 'Free Money', 2, -500)",
    "Mode that isn't allowed (CHECK)":
        "INSERT INTO batches VALUES ('PY-101-MAY', 'PY-101', 1, '2027-05-01', 'Telepathy')",
    "Student with no name (NOT NULL)":
        "INSERT INTO students (full_name, email, city) VALUES (NULL, 'ghost@example.com', 'Noida')",
}


def try_bad_insert(sql: str, db_path: Path = DB_PATH) -> str:
    """Attempt an insert that breaks a rule. Returns the database's answer.

    The change is rolled back either way, so the database stays clean.
    """
    conn = connect(db_path)
    try:
        conn.execute(sql)
        conn.rollback()
        return "⚠️ Accepted: no rule stopped this (rolled back anyway)."
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        return f"🛡️ Rejected: {exc}"
    finally:
        conn.close()


def enrol_with_payment(email: str, batch_code: str, amount: int, fail_halfway: bool = False,
                       db_path: Path = DB_PATH) -> str:
    """Enrol a student and record their payment as ONE transaction.

    With fail_halfway=True we raise an error between the two steps, like a power
    cut. 'with conn:' then rolls back the first step too: all or nothing.
    """
    conn = connect(db_path)
    try:
        with conn:
            conn.execute("INSERT INTO enrolments (student_id, batch_code, enrolled_on, status) "
                         "SELECT student_id, ?, date('now'), 'Active' FROM students WHERE email = ?",
                         (batch_code, email))
            if fail_halfway:
                raise RuntimeError("Simulated crash after step 1")
            conn.execute("UPDATE enrolments SET amount_paid_inr = ? "
                         "WHERE batch_code = ? AND student_id = (SELECT student_id FROM students WHERE email = ?)",
                         (amount, batch_code, email))
        return "✅ Committed: enrolment and payment saved together."
    except (RuntimeError, sqlite3.IntegrityError) as exc:
        return f"↩️ Rolled back: {exc}. Neither step was saved."
    finally:
        conn.close()


def count_enrolments(email: str, batch_code: str, db_path: Path = DB_PATH) -> int:
    """How many enrolments this student has in this batch (0 or 1, thanks to UNIQUE)."""
    _, rows = run_query(
        "SELECT COUNT(*) FROM enrolments e JOIN students s ON s.student_id = e.student_id "
        "WHERE s.email = ? AND e.batch_code = ?", (email, batch_code), db_path)
    return rows[0][0]
