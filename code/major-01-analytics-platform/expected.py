"""
expected.py - the answer sheet for the whole platform, worked out with pandas on your laptop.

Run:  python make_sources.py   then   python expected.py
It applies the same rules as the notebook (silver) and the warehouse procedure (gold), so you know
the right numbers before Fabric shows you any, including what each regional manager should see.
"""

import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(errors="replace")
HERE = Path(__file__).parent
LAKE = HERE / "data" / "lake"


def reference() -> dict[str, pd.DataFrame]:
    """Read the lists out of sql/reference.sql, so they exist in one place only."""
    text = re.sub(r"--.*", "", (HERE / "sql" / "reference.sql").read_text(encoding="utf-8"))
    tables = {}
    for name, columns, values in re.findall(r"INSERT INTO ref\.(\w+) \(([^)]*)\) VALUES(.*?);", text, re.S):
        rows = [[v.strip().strip("'") for v in row.split(",")] for row in re.findall(r"\(([^)]*)\)", values)]
        tables[name] = pd.DataFrame(rows, columns=[c.strip() for c in columns.split(",")])
    tables["targets"]["target_inr"] = tables["targets"]["target_inr"].astype(int)
    return tables


def silver(ref: dict) -> dict[str, pd.DataFrame]:
    orders = pd.concat([pd.read_csv(p, dtype=str) for p in sorted((LAKE / "orders").glob("*.csv"))], ignore_index=True)
    crm = pd.concat([pd.read_csv(p, dtype=str) for p in sorted((LAKE / "crm").glob("*.csv"))], ignore_index=True)
    docs = [json.loads(line) for p in sorted((LAKE / "returns").glob("*.jsonl"))
            for line in p.read_text(encoding="utf-8").splitlines()]
    counts = {"orders": len(orders), "customers": len(crm), "returns": len(docs)}

    customers = crm.assign(city=crm.city.str.strip(), tier=crm.tier.str.strip().str.capitalize())
    tidy = orders.assign(
        city=orders.city.str.strip().replace({"Bangalore": "Bengaluru", "Bombay": "Mumbai", "Gurgaon": "Gurugram"}),
        status=orders.status.str.strip().str.capitalize(), quantity=orders.quantity.astype(int),
        unit_price_inr=orders.unit_price_inr.str.replace(",", "").astype(int))
    latest = tidy.sort_values("exported_on", ascending=False, kind="stable").drop_duplicates("order_id")

    def reason(o) -> str | None:                       # the first broken rule, in the notebook's order
        if o.product_id not in products:
            return "unknown product"
        if o.customer_id not in people:
            return "unknown customer"
        if o.city not in cities:
            return "unknown city"
        if o.quantity <= 0:
            return "bad quantity"
        if o.unit_price_inr <= 0:
            return "bad price"
        return None if o.status in ("Delivered", "Cancelled") else "unknown status"

    products, people, cities = set(ref["products"].product_id), set(customers.customer_id), set(ref["cities"].city)
    reasons = pd.Series([reason(o) for o in latest.itertuples()], index=latest.index, dtype=object)
    good, bad = latest[reasons.isna()], latest.assign(reason=reasons)[reasons.notna()]
    returns = pd.DataFrame([{"return_id": d["return_id"], "order_id": d["order_id"], "refund_inr": d["refund"]["amount_inr"]}
                            for d in docs]).drop_duplicates("return_id")
    trusted = returns[returns.order_id.isin(good.order_id)]
    return {"bronze": counts, "customers": customers, "replaced": len(tidy) - len(latest), "orders": good,
            "quarantine": bad, "returns": trusted, "orphan_returns": len(returns) - len(trusted)}


def gold(ref: dict, s: dict) -> pd.DataFrame:
    """fact_sales with its dimensions already joined on: region, month, tier then and tier now."""
    f = s["orders"].merge(ref["cities"], on="city").merge(
        s["returns"].groupby("order_id").refund_inr.sum().reset_index(), on="order_id", how="left")
    f["refund_inr"] = f.refund_inr.fillna(0).astype(int)
    f["gross_inr"] = (f.quantity * f.unit_price_inr).where(f.status == "Delivered", 0)
    f["net_inr"] = f.gross_inr - f.refund_inr
    f["year_month"] = f.order_date.str[:7]
    snaps = s["customers"].assign(year_month=s["customers"].snapshot_date.str[:7])
    f = f.merge(snaps[["customer_id", "year_month", "tier"]], on=["customer_id", "year_month"])
    now = snaps[snaps.year_month == snaps.year_month.max()].set_index("customer_id").tier
    return f.assign(tier_today=f.customer_id.map(now))


def customer_versions(customers: pd.DataFrame) -> int:
    """How many rows the type 2 customer dimension should have."""
    c = customers.sort_values(["customer_id", "snapshot_date"])
    prev = c.groupby("customer_id")[["tier", "city"]].shift()
    return int((prev.tier.isna() | (prev.tier != c.tier) | (prev.city != c.city)).sum())


if __name__ == "__main__":
    if not LAKE.exists():
        raise SystemExit("Run 'python make_sources.py' first.")
    ref = reference()
    s = silver(ref)
    f = gold(ref, s)
    b = s["bronze"]
    print(f"BRONZE  orders {b['orders']:,} · customers {b['customers']:,} · returns {b['returns']}")
    print(f"SILVER  silver_orders {len(s['orders']):,} · replaced or repeated {s['replaced']} · quarantined {len(s['quarantine'])} "
          f"{s['quarantine'].reason.value_counts().sort_index().to_dict()}")
    print(f"        silver_customers {len(s['customers']):,} · silver_returns {len(s['returns'])} "
          f"({s['orphan_returns']} left out: no trusted order)")
    print(f"GOLD    fact_sales {len(f):,} · dim_customer {customer_versions(s['customers']):,} versions of {f.customer_id.nunique():,} buyers "
          f"and {s['customers'].customer_id.nunique():,} customers")
    print(f"        gross ₹{f.gross_inr.sum():,} · refunds ₹{f.refund_inr.sum():,} · net ₹{f.net_inr.sum():,} · "
          f"{(f.refund_inr > 0).sum()} returned · {(f.status == 'Cancelled').sum()} cancelled")

    t = ref["targets"].assign(year_month=ref["targets"].month_start.str[:7])
    by = f.groupby(["year_month", "region"]).net_inr.sum().reset_index().merge(t, on=["year_month", "region"])
    by["pct"] = (100 * by.net_inr / by.target_inr).round(1)
    print("\nNet sales as % of target")
    print(by.pivot(index="region", columns="year_month", values="pct").to_string())
    print("\nNet sales by tier            when ordered         today")
    for tier in ("Bronze", "Silver", "Gold"):
        print(f"  {tier:<20}{f[f.tier == tier].net_inr.sum():>17,}{f[f.tier_today == tier].net_inr.sum():>14,}")
    print("\nWhat each person should see in the report (row-level security)")
    for email, rows in ref["region_managers"].groupby("manager_email"):
        mine = f[f.region.isin(rows.region)]
        print(f"  {email:<28}{', '.join(rows.region):<26}{len(mine):>6,} orders   net ₹{mine.net_inr.sum():,}")
