"""
build_db.py - turn the flat spreadsheet into brightpath.db.

Run it with:  python build_db.py
It deletes and rebuilds the database every time, so you can always start clean.
"""

import sys

from db import DB_PATH, build_database, load_queries, run_query

sys.stdout.reconfigure(errors="replace")  # some Windows terminals can't print every character

report = build_database()
print(f"Built {DB_PATH.name}\n")
print("Rows per table:")
for table, n in report["counts"].items():
    print(f"  {table:<11} {n:>3}")

print(f"\nProblems found in the spreadsheet ({len(report['problems'])}):")
for p in report["problems"]:
    print("  -", p)

title, sql = next(iter(load_queries().items()))
columns, rows = run_query(sql)
print(f"\n{title}")
print("  " + " | ".join(columns))
for row in rows:
    print("  " + " | ".join(str(v) for v in row))
