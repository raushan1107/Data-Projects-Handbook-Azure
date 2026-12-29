"""
make_daily_files.py - ShopNest's daily order exports for 1 to 7 January 2027.

Every morning ShopNest's shop system drops yesterday's orders as one CSV.
Real files are never perfect, so these contain the problems a pipeline
must handle: duplicates, unknown products, bad dates, typos, and late
corrections to earlier days (returns and cancellations arrive later).

Run:  python make_daily_files.py   -> data/daily/orders_2027-01-01.csv ... 07
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "data" / "daily"
FIELDS = ["order_id", "order_date", "customer_id", "city", "product_id", "category",
          "quantity", "unit_price_inr", "payment_method", "status"]

# The same catalogue as M1 (id, category, price)
PRODUCTS = [("P001", "Kitchen", 899), ("P002", "Kitchen", 749), ("P003", "Kitchen", 549), ("P004", "Kitchen", 2199),
            ("P005", "Kitchen", 1149), ("P006", "Kitchen", 399), ("P007", "Cleaning", 299), ("P008", "Cleaning", 1299),
            ("P009", "Cleaning", 249), ("P010", "Cleaning", 599), ("P011", "Bedroom", 1099), ("P012", "Bedroom", 1499),
            ("P013", "Bedroom", 1399), ("P014", "Bedroom", 999), ("P015", "Dining", 2499), ("P016", "Dining", 1299),
            ("P017", "Dining", 449), ("P018", "Dining", 349), ("P019", "Decor", 1199), ("P020", "Decor", 699)]
CITIES = ["Noida", "Delhi", "Gurugram", "Mumbai", "Pune", "Bengaluru", "Hyderabad", "Chennai", "Kolkata", "Jaipur"]
PAYMENTS = ["UPI", "UPI", "UPI", "Card", "Card", "Cash on delivery", "Net banking"]
START = date(2027, 1, 1)
DAYS = 7


def clean_order(rng: random.Random, n: int, day: date) -> dict:
    pid, category, price = rng.choice(PRODUCTS)
    return {"order_id": f"SN2{day:%m%d}{n:04d}", "order_date": day.isoformat(),
            "customer_id": f"C{rng.randrange(1, 8001):05d}", "city": rng.choice(CITIES),
            "product_id": pid, "category": category, "quantity": str(rng.choice([1, 1, 1, 2, 2, 3])),
            "unit_price_inr": str(price), "payment_method": rng.choice(PAYMENTS), "status": "Delivered"}


def make_files(seed: int = 27) -> dict[str, int]:
    rng = random.Random(seed)
    OUT.mkdir(parents=True, exist_ok=True)
    days: dict[date, list[dict]] = {}
    for d in range(DAYS):
        day = START + timedelta(days=d)
        days[day] = [clean_order(rng, n, day) for n in range(1, rng.randint(150, 220) + 1)]

    def day(n: int) -> list[dict]:
        return days[START + timedelta(days=n - 1)]

    # Day 1: lower-case statuses (fixed, not rejected) and one exact duplicate line
    day(1)[3]["status"] = "delivered"
    day(1)[8]["status"] = "RETURNED"
    day(1).append(dict(day(1)[10]))
    # Day 2: unknown products and zero quantities
    for i in (5, 6, 7):
        day(2)[i]["product_id"] = "P099"
    for i in (20, 21):
        day(2)[i]["quantity"] = "0"
    # Day 3: missing customers, an impossible date, a future date
    for i in (2, 4):
        day(3)[i]["customer_id"] = ""
    day(3)[30]["order_date"] = "2027-13-03"
    day(3)[31]["order_date"] = "2027-01-09"
    # Day 4: a negative price and a status nobody recognises
    day(4)[12]["unit_price_inr"] = "-549"
    for i in (40, 41):
        day(4)[i]["status"] = "Shipped"
    # Day 5: eight of day 4's orders come back as returns (late corrections), plus a duplicate
    for src in day(4)[60:68]:
        day(5).append({**src, "status": "Returned"})
    day(5).append(dict(day(5)[0]))
    # Day 6: a clean day
    # Day 7: a row with no order id, and six of day 5's orders cancelled
    day(7)[15]["order_id"] = ""
    for src in day(5)[100:106]:
        day(7).append({**src, "status": "Cancelled"})

    written = {}
    for d, rows in days.items():
        path = OUT / f"orders_{d.isoformat()}.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        written[path.name] = len(rows)
    return written


if __name__ == "__main__":
    for name, n in make_files().items():
        print(f"{name}  {n:4} rows")
