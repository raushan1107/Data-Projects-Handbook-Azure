"""
make_sources.py - three months of ShopNest data, as three different systems export it.

Run:  python make_sources.py   ->  data/lake/
  orders/orders_2027-01-01.csv ... one file a day from the shop system (90 files)
  crm/customers_2027-01.csv ...    the CRM's customer list on the 1st of each month (3 files)
  returns/returns_2027-01.jsonl    one JSON document per return, from the support desk (3 files)

The fourth source, products, cities, managers and targets, lives in Azure SQL (sql/reference.sql).
Everything is fictional, and the seed keeps it identical for every learner. The files contain
the problems real exports have: orders sent twice, old city names, prices with commas,
products and customers that don't exist, and customers whose loyalty tier changes.
"""

import csv
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.stdout.reconfigure(errors="replace")      # some Windows terminals can't print every character
HERE = Path(__file__).parent
OUT = HERE / "data" / "lake"
START, DAYS = date(2027, 1, 1), 90            # 1 January to 31 March 2027
MONTHS = [date(2027, 1, 1), date(2027, 2, 1), date(2027, 3, 1)]

PRICES = {"P001": 899, "P002": 749, "P003": 549, "P004": 2199, "P005": 1149, "P006": 399, "P007": 299,
          "P008": 1299, "P009": 249, "P010": 599, "P011": 1099, "P012": 1499, "P013": 1399, "P014": 999,
          "P015": 2499, "P016": 1299, "P017": 449, "P018": 349, "P019": 1199, "P020": 699}
CITIES = ["Noida", "Delhi", "Gurugram", "Mumbai", "Pune", "Bengaluru", "Hyderabad", "Chennai", "Kolkata", "Jaipur"]
CITY_WEIGHTS = [8, 14, 8, 16, 11, 16, 11, 8, 5, 3]
OLD_NAMES = {"Bengaluru": "Bangalore", "Mumbai": "Bombay", "Gurugram": "Gurgaon"}   # the old spelling
PAYMENTS = ["UPI", "UPI", "UPI", "Card", "Card", "Cash on delivery", "Net banking"]
FIRST = ["Aarav", "Diya", "Kabir", "Meera", "Rohan", "Sana", "Ishaan", "Ananya", "Vihaan", "Fatima", "Arjun", "Neha"]
LAST = ["Sharma", "Iyer", "Khan", "Reddy", "Das", "Gupta", "Nair", "Joshi", "Patel", "Singh", "Verma", "Pillai"]
TIERS = ["Bronze", "Silver", "Gold"]
ORDER_FIELDS = ["order_id", "order_date", "customer_id", "city", "product_id", "quantity", "unit_price_inr",
                "payment_method", "status", "exported_on"]


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def make_customers(rng: random.Random) -> list[str]:
    """1,200 customers. Each month some move up a loyalty tier, and a few move city."""
    people = []
    for i in range(1, 1201):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        people.append({"id": f"C{i:05d}", "name": f"{first} {last}", "email": f"{first}.{last}{i}@example.com".lower(),
                       "city": rng.choices(CITIES, CITY_WEIGHTS)[0], "tier": rng.choices(TIERS, [70, 22, 8])[0]})
    for month in MONTHS:
        rows = []
        for p in people:
            if month != MONTHS[0]:
                if p["tier"] != "Gold" and rng.random() < 0.09:
                    p["tier"] = TIERS[TIERS.index(p["tier"]) + 1]
                if rng.random() < 0.01:
                    p["city"] = rng.choices(CITIES, CITY_WEIGHTS)[0]
            tier = p["tier"].upper() if rng.random() < 0.05 else p["tier"]          # messy capitals
            city = f" {p['city']} " if rng.random() < 0.05 else p["city"]           # stray spaces
            rows.append([p["id"], p["name"], p["email"], city, tier, month.isoformat()])
        write_csv(OUT / "crm" / f"customers_{month:%Y-%m}.csv",
                  ["customer_id", "full_name", "email", "city", "tier", "snapshot_date"], rows)
    return [p["id"] for p in people]


def make_orders(rng: random.Random, customers: list[str]) -> list[dict]:
    good, resend = [], []
    for d in range(DAYS):
        day = START + timedelta(days=d)
        todays = []
        for n in range(1, rng.randint(75, 110) + (35 if day.weekday() >= 5 else 0) + 1):     # weekends are busier
            pid = rng.choice(list(PRICES))
            city = rng.choices(CITIES, CITY_WEIGHTS)[0]
            todays.append({"order_id": f"SN7{day:%m%d}{n:04d}", "order_date": day.isoformat(),
                           "customer_id": rng.choice(customers), "city": city, "product_id": pid,
                           "quantity": str(rng.choice([1, 1, 1, 2, 2, 3])), "unit_price_inr": str(PRICES[pid]),
                           "payment_method": rng.choice(PAYMENTS),
                           "status": "Cancelled" if rng.random() < 0.03 else "Delivered",
                           "exported_on": day.isoformat()})
        rows = [dict(o) for o in todays]
        for o in rows:
            roll = rng.random()
            if roll < 0.04 and o["city"] in OLD_NAMES:
                o["city"] = OLD_NAMES[o["city"]]
            elif roll < 0.06:
                o["status"] = o["status"].lower()
            elif roll < 0.08 and int(o["unit_price_inr"]) >= 1000:
                o["unit_price_inr"] = f"{int(o['unit_price_inr']):,}"                  # "1,149"
            elif roll > 0.998:
                o["product_id"] = "P099"
            elif roll > 0.996:
                o["quantity"] = "0"
            elif roll > 0.994:
                o["customer_id"] = "C99999"
        # Yesterday's late changes: a few orders are sent again today, now cancelled
        rows += [{**o, "status": "Cancelled", "exported_on": day.isoformat()} for o in resend]
        resend = rng.sample(todays, 2)
        rows += [dict(rows[0])]                                                        # one exact duplicate a day
        write_csv(OUT / "orders" / f"orders_{day.isoformat()}.csv", ORDER_FIELDS, [[o[f] for f in ORDER_FIELDS] for o in rows])
        good += [o for o in todays if o["status"] == "Delivered" and o not in resend]
    return good


def make_returns(rng: random.Random, orders: list[dict]) -> int:
    by_month: dict[str, list[dict]] = {f"{m:%Y-%m}": [] for m in MONTHS}
    picked = rng.sample(orders, len(orders) * 6 // 100)                                # about 6% come back
    for i, o in enumerate(sorted(picked, key=lambda o: o["order_id"]), 1):
        when = min(date.fromisoformat(o["order_date"]) + timedelta(days=rng.randint(2, 9)), date(2027, 3, 31))
        full = int(o["quantity"]) * int(o["unit_price_inr"])
        amount = full if rng.random() < 0.85 else full // 2                            # some refunds are partial
        by_month[f"{when:%Y-%m}"].append({
            "return_id": f"R{i:05d}", "order_id": o["order_id"], "returned_on": when.isoformat(),
            "reason": rng.choice(["Damaged", "Wrong item", "Changed mind", "Late delivery"]),
            "refund": {"amount_inr": amount, "method": rng.choice(["Original payment", "Store credit"])}})
    by_month["2027-02"].append({"return_id": "R90001", "order_id": "SN799999999", "returned_on": "2027-02-11",
                                "reason": "Damaged", "refund": {"amount_inr": 899, "method": "Store credit"}})
    total = 0
    (OUT / "returns").mkdir(parents=True, exist_ok=True)
    for month, docs in by_month.items():
        docs = docs + docs[:3]                                                         # three sent twice
        with (OUT / "returns" / f"returns_{month}.jsonl").open("w", encoding="utf-8", newline="\n") as f:
            f.writelines(json.dumps(doc) + "\n" for doc in docs)
        total += len(docs)
    return total


if __name__ == "__main__":
    rng = random.Random(2027)
    customers = make_customers(rng)
    orders = make_orders(rng, customers)
    returns = make_returns(rng, orders)
    n_orders = sum(len(p.read_text(encoding="utf-8").splitlines()) - 1 for p in (OUT / "orders").glob("*.csv"))
    print(f"data/lake: {n_orders:,} order rows in {DAYS} files · {len(customers) * 3:,} customer rows in 3 files · "
          f"{returns} returns in 3 files")
