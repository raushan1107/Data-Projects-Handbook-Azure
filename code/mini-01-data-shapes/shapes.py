"""
shapes.py - the "data brain" of the Data Shapes Explorer.

Everything here is plain Python + pandas, so you can test it on its own,
reuse it in a notebook, or call it from another app. The web page (app.py)
only displays what these functions return.

What this file teaches (DP-900, "Describe core data concepts"):
  1. The three shapes of data: structured, semi-structured, unstructured
  2. Common file formats: CSV, JSON / JSON Lines, Parquet
  3. Row-based vs column-based storage, and why analytics prefers columns
  4. Transactional (OLTP) vs analytical (OLAP) workloads
"""

import json
import random
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
DATA = HERE / "data"          # the generated ShopNest export lives here
RAW = DATA / "raw"            # what ShopNest "sent us": csv, json, txt
OUT = DATA / "converted"      # what we produce: jsonl, parquet

# ---------------------------------------------------------------------------
# 1. A small, realistic ShopNest catalogue (fictional)
# ---------------------------------------------------------------------------
PRODUCTS = [
    # id,    name,                          category,   price, attributes (vary by product!)
    ("P001", "Cast Iron Tawa 28 cm",         "Kitchen",   899, {"material": "cast iron", "diameter_cm": 28}),
    ("P002", "Copper Water Bottle 1 L",      "Kitchen",   749, {"material": "copper", "capacity_l": 1.0}),
    ("P003", "Glass Storage Jar Set of 3",   "Kitchen",   549, {"material": "glass", "pieces": 3}),
    ("P004", "Steel Pressure Cooker 5 L",    "Kitchen",  2199, {"material": "stainless steel", "capacity_l": 5.0}),
    ("P005", "Non-stick Kadai 24 cm",        "Kitchen",  1149, {"material": "aluminium", "coating": "ceramic"}),
    ("P006", "Bamboo Chopping Board",        "Kitchen",   399, {"material": "bamboo"}),
    ("P007", "Microfibre Cloths Pack of 6",  "Cleaning",  299, {"pieces": 6, "colour": "assorted"}),
    ("P008", "Spin Mop with Bucket",         "Cleaning", 1299, {"bucket_l": 8}),
    ("P009", "Toilet Brush with Holder",     "Cleaning",  249, {"colour": "white"}),
    ("P010", "Laundry Basket Foldable",      "Cleaning",  599, {"capacity_l": 45, "colour": "grey"}),
    ("P011", "Cotton Bedsheet Double",       "Bedroom",  1099, {"material": "cotton", "thread_count": 210}),
    ("P012", "Memory Foam Pillow",           "Bedroom",  1499, {"material": "memory foam"}),
    ("P013", "Blackout Curtains 7 ft",       "Bedroom",  1399, {"length_ft": 7, "panels": 2}),
    ("P014", "Wooden Bedside Lamp",          "Bedroom",   999, {"material": "sheesham wood", "bulb": "E27"}),
    ("P015", "Ceramic Dinner Set 18 pc",     "Dining",   2499, {"material": "ceramic", "pieces": 18}),
    ("P016", "Steel Thali Set of 4",         "Dining",   1299, {"material": "stainless steel", "pieces": 4}),
    ("P017", "Glass Tumblers Set of 6",      "Dining",    449, {"material": "glass", "pieces": 6}),
    ("P018", "Cotton Table Runner",          "Dining",    349, {"material": "cotton", "length_cm": 180}),
    ("P019", "LED Desk Lamp",                "Decor",    1199, {"wattage": 6, "colour_modes": 3}),
    ("P020", "Indoor Plant Pot Set",         "Decor",     699, {"material": "ceramic", "pieces": 3}),
]
CITIES = ["Noida", "Delhi", "Gurugram", "Mumbai", "Pune", "Bengaluru", "Hyderabad", "Chennai", "Kolkata", "Jaipur"]
PAYMENTS = ["UPI", "UPI", "UPI", "Card", "Card", "Cash on delivery", "Net banking"]  # UPI is most common
STATUSES = ["Delivered"] * 8 + ["Returned", "Cancelled"]

REVIEWS = [
    "The cast iron tawa is heavy and heats evenly. Dosas come out crisp. Needs seasoning before first use.",
    "Copper bottle looks beautiful but the lid started leaking after two weeks. Asked for a replacement.",
    "Spin mop works well on tiles. The bucket wheel feels a little weak.",
    "Delivery was late by four days and nobody informed me. Product itself is fine.",
    "Bedsheet colour faded after the first wash. Not happy with the quality for this price.",
    "Dinner set arrived with one cracked plate. Support replaced it within a week, good service.",
    "Memory foam pillow helped my neck pain. Smells a bit at first, airing it out fixed that.",
    "LED desk lamp is bright and the three colour modes are useful for studying late.",
    "Pressure cooker whistle is loud but it cooks rajma quickly. Value for money.",
    "Glass jars are thinner than they look in the photos. One broke while washing.",
    "Laundry basket folds flat, very handy in a small flat. Good buy.",
    "Plant pots are cute, but the drainage hole is too small for my money plant.",
]


# ---------------------------------------------------------------------------
# 2. Generate the ShopNest export: one file of each shape
# ---------------------------------------------------------------------------
def make_dataset(n_orders: int = 50_000, seed: int = 7) -> dict:
    """Create data/raw/ with orders.csv, products.json and reviews/*.txt.

    A fixed seed makes the 'random' data identical on every laptop, so your
    numbers match the handbook's screenshots.
    """
    rng = random.Random(seed)
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / "reviews").mkdir(exist_ok=True)

    # --- structured: one row per order line, same columns every time ---------
    start = date(2026, 1, 1)
    rows = []
    for i in range(1, n_orders + 1):
        pid, _name, category, price, _attrs = rng.choice(PRODUCTS)
        rows.append({
            "order_id": f"SN{100000 + i}",
            "order_date": (start + timedelta(days=rng.randrange(0, 365))).isoformat(),
            "customer_id": f"C{rng.randrange(1, 8001):05d}",
            "city": rng.choice(CITIES),
            "product_id": pid,
            "category": category,
            "quantity": rng.choice([1, 1, 1, 1, 2, 2, 3]),
            "unit_price_inr": price,
            "payment_method": rng.choice(PAYMENTS),
            "status": rng.choice(STATUSES),
        })
    pd.DataFrame(rows).to_csv(RAW / "orders.csv", index=False)

    # --- semi-structured: nested JSON, and not every product has the same keys
    products = []
    for pid, name, category, price, attrs in PRODUCTS:
        doc = {"product_id": pid, "name": name, "category": category, "price_inr": price,
               "attributes": attrs, "tags": [category.lower()] + [w.lower() for w in name.split()[:2]]}
        if rng.random() < 0.5:  # only some products have size/stock variants
            doc["variants"] = [{"sku": f"{pid}-{s}", "size": s, "stock": rng.randrange(0, 200)}
                               for s in ("S", "M", "L")]
        products.append(doc)
    (RAW / "products.json").write_text(json.dumps(products, indent=2), encoding="utf-8")

    # --- unstructured: free text, no columns at all ---------------------------
    for n, text in enumerate(REVIEWS, start=1):
        (RAW / "reviews" / f"review_{n:02d}.txt").write_text(text + "\n", encoding="utf-8")

    return {"orders": len(rows), "products": len(products), "reviews": len(REVIEWS)}


# ---------------------------------------------------------------------------
# 3. Which shape is this file?
# ---------------------------------------------------------------------------
SHAPES = {
    ".csv": ("Structured", "Rows and columns with a fixed schema: every row has the same fields."),
    ".parquet": ("Structured", "A fixed schema stored column by column, with data types built in."),
    ".json": ("Semi-structured", "Self-describing fields that can nest and can differ between records."),
    ".jsonl": ("Semi-structured", "One JSON document per line: easy to append and to stream."),
    ".txt": ("Unstructured", "No schema at all: meaning is in the words, not in fields."),
    ".png": ("Unstructured", "Binary pixels: needs AI or a human to extract meaning."),
}


def classify(path: Path) -> tuple[str, str]:
    """Return (shape, reason) for a file, based on its format."""
    return SHAPES.get(path.suffix.lower(), ("Unknown", "Not a format this explorer knows."))


def list_raw_files() -> list[dict]:
    """Every file ShopNest sent, with its shape and size."""
    files = []
    for path in sorted(RAW.rglob("*")):
        if path.is_file():
            shape, reason = classify(path)
            files.append({"file": str(path.relative_to(DATA)).replace("\\", "/"), "shape": shape,
                          "size_kb": round(path.stat().st_size / 1024, 1), "why": reason})
    return files


# ---------------------------------------------------------------------------
# 4. Convert the same orders into three formats and race them
# ---------------------------------------------------------------------------
def _timed(fn, repeats: int = 3):
    """Run fn() and return (result, fastest time in milliseconds).

    We run it once untimed first (a warm-up), because the first call also pays
    one-off costs such as loading a library. Then we keep the best of a few
    runs, so a busy laptop doesn't distort the race.
    """
    result = fn()
    best = float("inf")
    for _ in range(repeats):
        t0 = time.perf_counter()
        result = fn()
        best = min(best, time.perf_counter() - t0)
    return result, round(best * 1000, 1)


def convert_orders() -> pd.DataFrame:
    """Write orders as JSON Lines and Parquet next to the original CSV.

    Returns one row per format: file size and how long a full read takes.
    """
    OUT.mkdir(parents=True, exist_ok=True)
    orders = pd.read_csv(RAW / "orders.csv")
    orders.to_json(OUT / "orders.jsonl", orient="records", lines=True)
    orders.to_parquet(OUT / "orders.parquet", index=False)  # columnar + compressed (snappy)

    readers = {
        "CSV": (RAW / "orders.csv", lambda p: pd.read_csv(p)),
        "JSON Lines": (OUT / "orders.jsonl", lambda p: pd.read_json(p, lines=True)),
        "Parquet": (OUT / "orders.parquet", lambda p: pd.read_parquet(p)),
    }
    results = []
    for fmt, (path, read) in readers.items():
        _, ms = _timed(lambda: read(path))
        results.append({"format": fmt, "file": path.name,
                        "size_kb": round(path.stat().st_size / 1024, 1), "full_read_ms": ms})
    return pd.DataFrame(results)


def column_read_race(columns=("category", "quantity", "unit_price_inr")) -> pd.DataFrame:
    """Read only a few columns. Parquet can skip the others; CSV can't.

    This is the heart of 'columnar storage': analytics usually needs a few
    columns from many rows, so a format that stores columns together wins.
    """
    cols = list(columns)
    _, csv_ms = _timed(lambda: pd.read_csv(RAW / "orders.csv", usecols=cols))
    _, pq_ms = _timed(lambda: pd.read_parquet(OUT / "orders.parquet", columns=cols))
    return pd.DataFrame([
        {"format": "CSV (row-based)", "columns_read": len(cols), "read_ms": csv_ms,
         "what_happens": "Every line is still scanned and split; unwanted values are thrown away."},
        {"format": "Parquet (column-based)", "columns_read": len(cols), "read_ms": pq_ms,
         "what_happens": "Only the requested column chunks are read from disk."},
    ])


# ---------------------------------------------------------------------------
# 5. Transactional (OLTP) vs analytical (OLAP) questions on the same data
# ---------------------------------------------------------------------------
def load_orders() -> pd.DataFrame:
    """Load the orders (Parquet if converted already, else CSV) and add a line total."""
    pq = OUT / "orders.parquet"
    orders = pd.read_parquet(pq) if pq.exists() else pd.read_csv(RAW / "orders.csv")
    orders["line_total_inr"] = orders["quantity"] * orders["unit_price_inr"]
    return orders


def transactional_lookup(orders: pd.DataFrame, order_id: str) -> pd.DataFrame:
    """OLTP-style: find ONE record fast, by its key. 'Where is my order?'"""
    return orders.loc[orders["order_id"] == order_id.strip().upper()]


def analytical_summary(orders: pd.DataFrame, by: str = "category") -> pd.DataFrame:
    """OLAP-style: scan MANY rows, keep few columns, aggregate. 'Which category earns most?'"""
    delivered = orders.loc[orders["status"] == "Delivered"]
    summary = (delivered.groupby(by, as_index=False)
               .agg(orders=("order_id", "count"), revenue_inr=("line_total_inr", "sum"))
               .sort_values("revenue_inr", ascending=False))
    summary["share_pct"] = (100 * summary["revenue_inr"] / summary["revenue_inr"].sum()).round(1)
    return summary.reset_index(drop=True)


# ---------------------------------------------------------------------------
# 6. Semi-structured -> structured: flatten nested JSON into a table
# ---------------------------------------------------------------------------
def load_products_json() -> list[dict]:
    return json.loads((RAW / "products.json").read_text(encoding="utf-8"))


def flatten_products(products: list[dict]) -> pd.DataFrame:
    """Turn nested product documents into flat columns.

    'attributes.material', 'attributes.capacity_l', ... become columns. A product
    that lacks a key gets an empty cell (NaN): the price of forcing a flexible
    shape into a fixed one.
    """
    flat = pd.json_normalize(products, sep=".")
    flat["tags"] = flat["tags"].apply(", ".join)
    if "variants" in flat:
        flat["variant_count"] = flat["variants"].apply(lambda v: len(v) if isinstance(v, list) else 0)
        flat = flat.drop(columns="variants")
    return flat


def explode_variants(products: list[dict]) -> pd.DataFrame:
    """One row per variant (a 'child' table), keeping product_id as the link.

    Only some products have variants, so we pick those first: json_normalize
    needs the record_path key to exist in every document it is given.
    """
    with_variants = [p for p in products if "variants" in p]
    if not with_variants:
        return pd.DataFrame()
    return pd.json_normalize(with_variants, record_path="variants", meta=["product_id", "name"])
