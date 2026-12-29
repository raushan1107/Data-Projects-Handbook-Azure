"""
events.py - 15 minutes of ShopNest order events, the same every time (seed 2027).

Minute by minute it's a normal morning, except:
  minutes 5-7   FLASH SALE: about four times as many orders, mostly Electronics
  minutes 10-11 UPI OUTAGE: most UPI payments fail
The monitor you build must make both of these obvious within a minute.

Each event is a small JSON document, for example:
{"event_id": "E000123", "offset_s": 61.4, "order_id": "SN-80123", "city": "Pune",
 "category": "Kitchen", "amount_inr": 1499, "payment_method": "UPI", "status": "placed"}
offset_s is seconds after the start. producer.py turns it into a real event_time.
"""

import random

MINUTES = 15
BASE_PER_SECOND = 2.0
FLASH_SALE = range(5, 8)        # minutes 5, 6, 7
UPI_OUTAGE = range(10, 12)      # minutes 10, 11

CITIES = ["Bengaluru", "Mumbai", "Delhi", "Pune", "Hyderabad", "Chennai", "Kolkata", "Jaipur"]
CITY_WEIGHTS = [20, 18, 17, 12, 12, 10, 6, 5]
CATEGORIES = {  # category: (weight, low price, high price)
    "Electronics": (20, 999, 24999), "Fashion": (30, 299, 2999), "Kitchen": (20, 199, 4999),
    "Books": (15, 149, 899), "Beauty": (15, 149, 1999),
}
PAYMENTS = ["UPI", "Card", "COD", "Wallet"]
PAYMENT_WEIGHTS = [55, 25, 12, 8]


def generate(seed: int = 2027) -> list[dict]:
    rng = random.Random(seed)
    events, n = [], 0
    for second in range(MINUTES * 60):
        minute = second // 60
        rate = BASE_PER_SECOND * (4 if minute in FLASH_SALE else 1)
        count = sum(rng.random() < rate / 12 for _ in range(12))  # 0-12 events, averaging `rate`
        for fraction in sorted(rng.randrange(1000) for _ in range(count)):   # in time order within the second
            n += 1
            flash = minute in FLASH_SALE
            cat_weights = [w * (6 if flash and c == "Electronics" else 1) for c, (w, _, _) in CATEGORIES.items()]
            category = rng.choices(list(CATEGORIES), cat_weights)[0]
            _, low, high = CATEGORIES[category]
            amount = round(rng.uniform(low, high) * (0.7 if flash else 1)) // 10 * 10 + 9   # prices end in 9
            payment = rng.choices(PAYMENTS, PAYMENT_WEIGHTS)[0]
            fail_chance = 0.70 if (minute in UPI_OUTAGE and payment == "UPI") else 0.03
            if payment == "COD":
                fail_chance = 0.0                                     # nothing to fail: paid on delivery
            events.append({
                "event_id": f"E{n:06d}",
                "offset_s": second + fraction / 1000,
                "order_id": f"SN-{80000 + n}",
                "city": rng.choices(CITIES, CITY_WEIGHTS)[0],
                "category": category,
                "amount_inr": amount,
                "payment_method": payment,
                "status": "payment_failed" if rng.random() < fail_chance else "placed",
            })
    return events


if __name__ == "__main__":
    ev = generate()
    print(f"{len(ev)} events over {MINUTES} minutes. First one:\n{ev[0]}")
