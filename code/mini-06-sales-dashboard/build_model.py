"""
build_model.py - turn ShopNest's flat orders export into a STAR SCHEMA for Power BI.

What this file teaches (DP-900, "Analytics workloads" and "Data visualization"):
  1. Fact tables (events you measure) vs dimension tables (things you slice by)
  2. A proper date table: one row per day, no gaps
  3. Keys: each dimension row is unique; every fact row finds its dimensions

Run:  python build_model.py     -> writes model/*.csv for Power BI Desktop to import
"""

import json
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

load_dotenv()
HERE = Path(__file__).parent
MODEL = HERE / "model"

# Where each city is. In a real company this comes from a master-data table.
CITY_INFO = {
    "Noida": ("Uttar Pradesh", "North"), "Delhi": ("Delhi", "North"), "Gurugram": ("Haryana", "North"),
    "Jaipur": ("Rajasthan", "North"), "Mumbai": ("Maharashtra", "West"), "Pune": ("Maharashtra", "West"),
    "Bengaluru": ("Karnataka", "South"), "Hyderabad": ("Telangana", "South"), "Chennai": ("Tamil Nadu", "South"),
    "Kolkata": ("West Bengal", "East"),
}


def source_dir() -> Path:
    path = Path(os.getenv("SOURCE_DIR", "../shopnest-data-shapes/data/raw"))
    path = path if path.is_absolute() else (HERE / path).resolve()
    if not (path / "orders.csv").exists():
        raise FileNotFoundError(f"Can't find M1's orders.csv in {path}. Run 'python make_data.py' in your M1 "
                                "folder, or set SOURCE_DIR in .env.")
    return path


def build_fact(orders: pd.DataFrame) -> pd.DataFrame:
    """One row per order line. Only keys, numbers and a few low-cardinality attributes."""
    fact = orders[["order_id", "order_date", "customer_id", "city", "product_id",
                   "quantity", "unit_price_inr", "payment_method", "status"]].copy()
    fact["sales_inr"] = fact["quantity"] * fact["unit_price_inr"]
    return fact


def build_dim_date(orders: pd.DataFrame) -> pd.DataFrame:
    """Every day of every year in the data, even days with no sales.

    Time-intelligence functions in DAX (DATEADD, TOTALYTD...) need a
    complete, gap-free date column marked as the model's date table.
    """
    dates = pd.to_datetime(orders["order_date"])
    days = pd.date_range(f"{dates.min().year}-01-01", f"{dates.max().year}-12-31", freq="D")
    return pd.DataFrame({
        "date": days.strftime("%Y-%m-%d"),
        "year": days.year,
        "quarter": "Q" + days.quarter.astype(str),
        "month_number": days.month,
        "month": days.strftime("%b"),
        "year_month": days.strftime("%Y-%m"),
        "weekday": days.strftime("%a"),
        "is_weekend": days.dayofweek >= 5,
    })


def build_dim_product(products: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([{"product_id": p["product_id"], "product_name": p["name"],
                          "category": p["category"], "list_price_inr": p["price_inr"]} for p in products])


def build_dim_city() -> pd.DataFrame:
    return pd.DataFrame([{"city": c, "state": s, "region": r} for c, (s, r) in CITY_INFO.items()])


def build_dim_customer(orders: pd.DataFrame) -> pd.DataFrame:
    """One row per customer, with a simple segment based on how often they order."""
    per = orders.groupby("customer_id").agg(first_order=("order_date", "min"), orders=("order_id", "count"))
    per["segment"] = pd.cut(per["orders"], bins=[0, 4, 8, 10_000], labels=["Occasional", "Regular", "Loyal"])
    return per.reset_index()


def build_model(src: Path | None = None) -> dict[str, pd.DataFrame]:
    src = src or source_dir()
    orders = pd.read_csv(src / "orders.csv")
    products = json.loads((src / "products.json").read_text(encoding="utf-8"))
    return {
        "fact_sales": build_fact(orders),
        "dim_date": build_dim_date(orders),
        "dim_product": build_dim_product(products),
        "dim_city": build_dim_city(),
        "dim_customer": build_dim_customer(orders),
    }


def check_keys(model: dict[str, pd.DataFrame]) -> list[str]:
    """The two rules of a star schema. Returns a list of problems (empty = good)."""
    problems = []
    links = [("dim_date", "date", "order_date"), ("dim_product", "product_id", "product_id"),
             ("dim_city", "city", "city"), ("dim_customer", "customer_id", "customer_id")]
    fact = model["fact_sales"]
    for dim, key, fk in links:
        if model[dim][key].duplicated().any():
            problems.append(f"{dim}.{key} has duplicates: the 'one' side of a relationship must be unique.")
        missing = set(fact[fk]) - set(model[dim][key])
        if missing:
            problems.append(f"{len(missing)} fact_sales.{fk} values have no row in {dim}, e.g. {sorted(missing)[:3]}.")
    return problems


if __name__ == "__main__":
    model = build_model()
    MODEL.mkdir(exist_ok=True)
    for name, df in model.items():
        df.to_csv(MODEL / f"{name}.csv", index=False)
        print(f"{name:13} {len(df):6,} rows  {len(df.columns):2} columns  -> model/{name}.csv")
    problems = check_keys(model)
    print("\nKeys:", "✅ every dimension key is unique and every fact row finds its dimensions"
          if not problems else "\n  ❌ " + "\n  ❌ ".join(problems))
