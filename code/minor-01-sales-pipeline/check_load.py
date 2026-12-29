"""
check_load.py - did the pipeline do what it should? Compare Azure SQL with expected.py.

Run after the pipeline has loaded some days:   python check_load.py
"""

from contextlib import closing
from datetime import date

import db
import expected

try:
    with closing(db.connect()) as conn:
        _, log = db.run_query(conn, "SELECT run_date, rows_staged, rows_inserted, rows_updated, rows_unchanged, "
                                    "rows_rejected FROM etl.load_log ORDER BY log_id")
        _, totals = db.run_query(conn, "SELECT COUNT(*), COALESCE(SUM(sales_inr), 0) FROM dbo.fact_orders")
except Exception as exc:
    raise SystemExit(f"❌ {db.friendly_error(exc)}")

if not log:
    raise SystemExit("etl.load_log is empty: the pipeline hasn't run yet (or setup_db.py was run again after it).")

# Replay the expected results for exactly the runs Azure made, in the same order
fact, all_ok = {}, True
print(f"{'run_date':<12}{'staged':>7}{'inserted':>9}{'updated':>8}{'unchanged':>10}{'rejected':>9}")
for run_date, *got in log:
    d = run_date if isinstance(run_date, date) else date.fromisoformat(str(run_date))
    want = expected.load_day(fact, d)
    want = [want["staged"], want["inserted"], want["updated"], want["unchanged"], want["rejected"]]
    ok = list(got) == want
    all_ok &= ok
    print(f"{d.isoformat():<12}" + "".join(f"{v:>{w}}" for v, w in zip(got, (7, 9, 8, 10, 9)))
          + ("   ✓" if ok else f"   ✗ expected {want}"))

t = expected.totals(fact)
orders, sales = totals[0]
ok = (orders, sales) == (t["orders"], t["sales_inr"])
all_ok &= ok
print(f"\nfact_orders: {orders:,} orders · ₹{sales:,}" + ("   ✓" if ok else f"   ✗ expected {t['orders']:,} · ₹{t['sales_inr']:,}"))
print("\nEverything matches. ✅" if all_ok else "\nSomething differs. Check the pipeline run in Monitor. ❌")
