"""
check_model.py - the numbers your Power BI report should show, worked out in pandas.

Build the report, then compare: if a card or a bar doesn't match, a relationship
or a measure is wrong. This is how analysts test a dashboard.

Run:  python check_model.py
"""

import pandas as pd

from build_model import build_model


def measures(fact: pd.DataFrame) -> dict:
    """The same definitions as measures.dax, one by one."""
    orders = len(fact)
    total = fact["sales_inr"].sum()
    return {
        "Total Sales": total,
        "Orders": orders,
        "Delivered Sales": fact.loc[fact["status"] == "Delivered", "sales_inr"].sum(),
        "Return Rate": (fact["status"] == "Returned").sum() / orders if orders else None,
        "Avg Order Value": total / orders if orders else None,
        "UPI Share": (fact["payment_method"] == "UPI").sum() / orders if orders else None,
    }


def monthly(fact: pd.DataFrame) -> pd.DataFrame:
    """Delivered sales per month, last month's value, and the MoM % change."""
    delivered = fact[fact["status"] == "Delivered"].copy()
    delivered["year_month"] = delivered["order_date"].str[:7]
    out = delivered.groupby("year_month")["sales_inr"].sum().rename("Delivered Sales").to_frame()
    out["Delivered Sales LM"] = out["Delivered Sales"].shift(1)
    out["Delivered Sales MoM %"] = (out["Delivered Sales"] - out["Delivered Sales LM"]) / out["Delivered Sales LM"]
    return out.reset_index()


def by(fact: pd.DataFrame, dim: pd.DataFrame, key: str, column: str) -> pd.DataFrame:
    """Slice the measures by a dimension column, the way a visual does."""
    joined = fact.merge(dim[[key, column]], on=key, how="left")
    rows = [{column: value, **measures(group)} for value, group in joined.groupby(column, observed=True)]
    return pd.DataFrame(rows).sort_values("Total Sales", ascending=False)


def fmt(name: str, value) -> str:
    if value is None or pd.isna(value):
        return "(blank)"
    if name in ("Return Rate", "UPI Share") or name.endswith("%"):
        return f"{value:.2%}"
    if name == "Orders":
        return f"{value:,}"
    return f"₹{value:,.0f}" if name != "Avg Order Value" else f"₹{value:,.2f}"


if __name__ == "__main__":
    model = build_model()
    fact = model["fact_sales"]
    print("Cards (no filters):")
    for name, value in measures(fact).items():
        print(f"  {name:16} {fmt(name, value)}")

    print("\nBy category:")
    for _, row in by(fact, model["dim_product"], "product_id", "category").iterrows():
        print(f"  {row['category']:9} sales {fmt('Total Sales', row['Total Sales']):>13}   "
              f"return rate {fmt('Return Rate', row['Return Rate'])}")

    print("\nBy region:")
    for _, row in by(fact, model["dim_city"], "city", "region").iterrows():
        print(f"  {row['region']:6} sales {fmt('Total Sales', row['Total Sales']):>13}")

    print("\nDelivered sales by month:")
    for _, row in monthly(fact).iterrows():
        print(f"  {row['year_month']}  {fmt('Total Sales', row['Delivered Sales']):>12}   "
              f"MoM {fmt('Delivered Sales MoM %', row['Delivered Sales MoM %'])}")
