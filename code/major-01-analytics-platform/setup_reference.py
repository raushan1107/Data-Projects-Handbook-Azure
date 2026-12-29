"""
setup_reference.py - create the "ref" schema in shopnest_dw: products, cities, managers and targets.

Run once, as the server's Entra admin (az login):   python setup_reference.py
Safe to run again: it rebuilds only the ref schema, never N1's tables.
"""

import os
import re
import sys
from contextlib import closing

import db

sys.stdout.reconfigure(errors="replace")
EMAIL = os.getenv("FABRIC_USER_EMAIL", "").strip().lower()

if EMAIL and not re.fullmatch(r"[^@\s']+@[^@\s']+\.[^@\s']+", EMAIL):
    raise SystemExit("FABRIC_USER_EMAIL in .env doesn't look like an email address.")
try:
    with closing(db.connect()) as conn:
        print(f"Running reference.sql: {db.run_script(conn, 'reference.sql')} batch(es)")
        if EMAIL:   # you become the South manager, so row-level security can be tested as yourself
            db.run_query(conn, "UPDATE ref.region_managers SET manager_email = ? WHERE region = 'South'", (EMAIL,))
        for table in ("products", "cities", "region_managers", "targets"):
            _, rows = db.run_query(conn, f"SELECT COUNT(*) FROM ref.{table}")
            print(f"  ref.{table}: {rows[0][0]} rows")
    print("South's manager is " + (EMAIL or "south.manager@example.com (set FABRIC_USER_EMAIL in .env to test as yourself)"))
except Exception as exc:
    raise SystemExit(db.friendly_error(exc))
