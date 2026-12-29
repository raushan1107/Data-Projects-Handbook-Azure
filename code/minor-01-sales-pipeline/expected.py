"""
expected.py - what the pipeline SHOULD do, worked out in plain Python.

It applies the same rules as etl.usp_load_orders, in the same order, to the
same files, so you know the right answer before you look at Azure:
rows inserted, updated, unchanged and refused for each day, and the totals.

Run:  python expected.py            (all seven days, then day 7 again)
"""

import csv
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
DAILY = HERE / "data" / "daily"
PRODUCTS = {f"P{n:03d}" for n in range(1, 21)}
STATUSES = {"delivered", "returned", "cancelled"}


def to_date(text: str):
    try:
        return date.fromisoformat(text) if len(text) == 10 else None
    except ValueError:
        return None


def to_int(text: str):
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def reason_for(row: dict, seen: set, run_date: date) -> str | None:
    """The first rule a row breaks, in the same order as the procedure."""
    order_id = (row["order_id"] or "").strip()
    if not order_id:
        return "missing order_id"
    if row["order_id"] in seen:
        return "duplicate in file"
    seen.add(row["order_id"])
    d = to_date(row["order_date"])
    if d is None:
        return "bad order_date"
    if d > run_date:
        return "order_date in the future"
    if not (row["customer_id"] or "").strip():
        return "missing customer_id"
    if row["product_id"] not in PRODUCTS:
        return "unknown product_id"
    q = to_int(row["quantity"])
    if q is None or q <= 0:
        return "bad quantity"
    p = to_int(row["unit_price_inr"])
    if p is None or p <= 0:
        return "bad price"
    if (row["status"] or "").strip().lower() not in STATUSES:
        return "unknown status"
    return None


def load_day(fact: dict, run_date: date) -> dict:
    """One pipeline run: check, then upsert into `fact` (a dict standing in for dbo.fact_orders)."""
    path = DAILY / f"orders_{run_date.isoformat()}.csv"
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    seen, result = set(), {"staged": len(rows), "inserted": 0, "updated": 0, "unchanged": 0, "rejected": 0, "reasons": {}}
    for row in rows:
        reason = reason_for(row, seen, run_date)
        if reason:
            result["rejected"] += 1
            result["reasons"][reason] = result["reasons"].get(reason, 0) + 1
            continue
        status = row["status"].strip().capitalize()
        new = {"order_date": row["order_date"], "quantity": int(row["quantity"]), "price": int(row["unit_price_inr"]),
               "payment": row["payment_method"].strip(), "status": status}
        old = fact.get(row["order_id"].strip())
        if old is None:
            fact[row["order_id"].strip()] = new
            result["inserted"] += 1
        elif (old["status"], old["quantity"], old["price"], old["payment"]) != (new["status"], new["quantity"], new["price"], new["payment"]):
            old.update({k: new[k] for k in ("status", "quantity", "price", "payment")})
            result["updated"] += 1
        else:
            result["unchanged"] += 1
    return result


def totals(fact: dict) -> dict:
    return {"orders": len(fact), "sales_inr": sum(o["quantity"] * o["price"] for o in fact.values()),
            "returned": sum(o["status"] == "Returned" for o in fact.values()),
            "cancelled": sum(o["status"] == "Cancelled" for o in fact.values())}


def run_all() -> tuple[list[tuple[date, dict]], dict]:
    fact: dict = {}
    runs = []
    days = sorted(date.fromisoformat(p.stem.removeprefix("orders_")) for p in DAILY.glob("orders_*.csv"))
    for d in days + days[-1:]:          # the last day twice: a re-run must change nothing
        runs.append((d, load_day(fact, d)))
    return runs, totals(fact)


if __name__ == "__main__":
    if not DAILY.exists():
        raise SystemExit("Run 'python make_daily_files.py' first.")
    runs, t = run_all()
    print(f"{'run_date':<12}{'staged':>7}{'inserted':>9}{'updated':>8}{'unchanged':>10}{'rejected':>9}   reasons")
    for d, r in runs:
        reasons = ", ".join(f"{k} {v}" for k, v in sorted(r["reasons"].items()))
        print(f"{d.isoformat():<12}{r['staged']:>7}{r['inserted']:>9}{r['updated']:>8}{r['unchanged']:>10}{r['rejected']:>9}   {reasons}")
    print(f"\nfact_orders: {t['orders']:,} orders · ₹{t['sales_inr']:,} sales · {t['returned']} returned · {t['cancelled']} cancelled")
    print(f"rejected in total (first runs): {sum(r['rejected'] for _, r in runs[:-1])}")
