"""
local_twin.py - the answer sheet: what the live dashboard SHOULD show, worked out in plain Python.

Run:  python local_twin.py
It uses the same events as producer.py, grouped into 1-minute tumbling windows,
exactly like the KQL in kql/queries.kql and the Stream Analytics query in asa/.
"""

from collections import Counter, defaultdict

import events

ALERT_FAILURE_RATE = 0.20     # alert when more than 20% of a minute's orders fail payment...
ALERT_MIN_ORDERS = 30         # ...and the minute had enough orders to mean something
SPIKE_FACTOR = 2.0            # flag a minute with more than twice the median orders per minute


def per_minute(evs: list[dict]) -> list[dict]:
    buckets = defaultdict(list)
    for e in evs:
        buckets[int(e["offset_s"] // 60)].append(e)
    rows = []
    for minute in sorted(buckets):
        b = buckets[minute]
        failed = sum(e["status"] == "payment_failed" for e in b)
        upi = [e for e in b if e["payment_method"] == "UPI"]
        rows.append({
            "minute": minute,
            "orders": len(b),
            "failed": failed,
            "failure_rate": failed / len(b),
            "upi_failure_rate": sum(e["status"] == "payment_failed" for e in upi) / len(upi) if upi else 0.0,
            "sales_inr": sum(e["amount_inr"] for e in b if e["status"] == "placed"),
            "top_category": Counter(e["category"] for e in b).most_common(1)[0][0],
        })
    return rows


def alerts(rows: list[dict]) -> list[str]:
    counts = sorted(r["orders"] for r in rows)
    median = counts[len(counts) // 2]
    out = []
    for r in rows:
        if r["orders"] > SPIKE_FACTOR * median:
            out.append(f"minute {r['minute']:>2}: ORDER SPIKE ({r['orders']} orders, median {median}; top: {r['top_category']})")
        if r["orders"] >= ALERT_MIN_ORDERS and r["failure_rate"] > ALERT_FAILURE_RATE:
            out.append(f"minute {r['minute']:>2}: PAYMENT FAILURES {r['failure_rate']:.0%} (UPI {r['upi_failure_rate']:.0%})")
    return out


if __name__ == "__main__":
    evs = events.generate()
    rows = per_minute(evs)
    print(f"{len(evs)} events · {sum(r['failed'] for r in rows)} failed payments · "
          f"₹{sum(r['sales_inr'] for r in rows):,} placed\n")
    print(f"{'min':>3}{'orders':>8}{'failed':>8}{'fail %':>8}{'UPI fail %':>11}{'sales ₹':>12}  top category")
    for r in rows:
        print(f"{r['minute']:>3}{r['orders']:>8}{r['failed']:>8}{r['failure_rate']:>8.0%}{r['upi_failure_rate']:>11.0%}"
              f"{r['sales_inr']:>12,}  {r['top_category']}")
    print("\nAlerts the monitor should raise:")
    for a in alerts(rows):
        print("  ⚠️ ", a)
