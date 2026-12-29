"""
setup_hub.py - create the hub schema in the brightpath database and load the term's data.

Run once, as the server's Entra admin (az login):   python setup_hub.py
Safe to run again, but it resets the hub tables. M3's own tables are not touched.
"""

import csv
import os
import re
import sys
from contextlib import closing
from pathlib import Path

import hub_db

sys.stdout.reconfigure(errors="replace")
DATA = Path(__file__).parent / "data"
TABLES = ["mentors", "batches", "students", "sessions", "assessments"]      # parents before children
EMAIL = os.getenv("FABRIC_USER_EMAIL", "").strip().lower()


def load(conn, table: str) -> int:
    with (DATA / f"{table}.csv").open(newline="", encoding="utf-8") as f:
        header, *rows = list(csv.reader(f))
    marks = ", ".join("?" * len(header))
    with closing(conn.cursor()) as cur:
        cur.executemany(f"INSERT INTO hub.{table} ({', '.join(header)}) VALUES ({marks})", [tuple(r) for r in rows])
    return len(rows)


if __name__ == "__main__":
    if not DATA.exists():
        raise SystemExit("Run 'python make_data.py' first.")
    if EMAIL and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", EMAIL):
        raise SystemExit("FABRIC_USER_EMAIL in .env doesn't look like an email address.")
    try:
        with closing(hub_db.connect("azure")) as conn:
            print(f"Running schema.sql: {hub_db.run_script(conn, 'schema.sql')} batch(es)")
            for table in TABLES:
                print(f"  hub.{table:<14}{load(conn, table):>5} rows")
            if EMAIL:
                hub_db.query(conn, "UPDATE hub.mentors SET email = ? WHERE mentor_id = 1", (EMAIL,))
        print("Mentor 1 is " + (EMAIL or "asha.mentor@example.com (set FABRIC_USER_EMAIL to test security as yourself)"))
    except Exception as exc:
        raise SystemExit(hub_db.friendly_error(exc))
