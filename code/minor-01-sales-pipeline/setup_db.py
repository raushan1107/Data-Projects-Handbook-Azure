"""
setup_db.py - create the tables, the load procedure and the factory's database user.

Run once, as the server's Entra admin (az login):   python setup_db.py
Safe to run again, but it EMPTIES the tables (schema.sql recreates them).
"""

import os
import re
from contextlib import closing

import db

ADF_NAME = os.getenv("ADF_NAME", "").strip()
if not re.fullmatch(r"[A-Za-z0-9-]{3,63}", ADF_NAME):   # it goes into SQL text, so check it strictly
    raise SystemExit("Set ADF_NAME in .env to your data factory's name, for example adf-rrdata-priya.")

try:
    with closing(db.connect()) as conn:
        for script in ("schema.sql", "procedures.sql"):
            print(f"Running {script}: {db.run_script(conn, script)} batch(es)")
        security = (db.SQL_DIR / "security.sql").read_text(encoding="utf-8").replace("ADF_NAME", ADF_NAME)
        with closing(conn.cursor()) as cur:
            for batch in db.split_batches(security):
                cur.execute(batch)
        print(f"Created database user [{ADF_NAME}] for the factory's managed identity.")
        _, rows = db.run_query(conn, "SELECT COUNT(*) FROM dbo.products")
        print(f"dbo.products has {rows[0][0]} rows. Ready for the pipeline.")
except Exception as exc:
    if "Principal" in str(exc) and "could not be found" in str(exc):
        raise SystemExit(f"❌ Entra ID has no identity called {ADF_NAME}. Check the factory's name, and that its "
                         "system-assigned managed identity is on (Data Factory → Managed identities).")
    raise SystemExit(f"❌ {db.friendly_error(exc)}")
