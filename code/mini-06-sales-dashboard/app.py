"""
app.py - a "twin" of the Power BI report, in Streamlit.

Why a twin? Power BI Desktop runs only on Windows. This page shows the same
measures from the same star schema, so Mac users can follow along, and
everyone can check their Power BI numbers against it.

Run:  streamlit run app.py
"""

import pandas as pd
import streamlit as st

from build_model import build_model
from check_model import by, fmt, measures, monthly

BLUE = "#257de0"  # one series per chart, so one colour

st.set_page_config(page_title="ShopNest Sales Dashboard", page_icon="📊", layout="wide")
st.title("📊 ShopNest Sales Dashboard")
st.caption("Mini project 6 · the same star schema and measures as the Power BI report")


@st.cache_data
def load():
    return build_model()


try:
    model = load()
except FileNotFoundError as exc:
    st.error(str(exc))
    st.stop()

fact = model["fact_sales"]
product, city = model["dim_product"], model["dim_city"]
months = sorted(fact["order_date"].str[:7].unique())

# --- Slicers, in one row above the visuals --------------------------------------
c1, c2, c3 = st.columns([2, 1, 1])
start, end = c1.select_slider("Months", options=months, value=(months[0], months[-1]))
categories = c2.multiselect("Category", sorted(product["category"].unique()))
regions = c3.multiselect("Region", sorted(city["region"].unique()))

# Filters on dimensions travel to the fact through the relationships
sliced = fact
if categories:
    sliced = sliced[sliced["product_id"].isin(product.loc[product["category"].isin(categories), "product_id"])]
if regions:
    sliced = sliced[sliced["city"].isin(city.loc[city["region"].isin(regions), "city"])]
in_range = sliced[sliced["order_date"].str[:7].between(start, end)]

if in_range.empty:
    st.warning("No sales for this selection.")
    st.stop()

# --- Cards ------------------------------------------------------------------------
m = measures(in_range)
trend = monthly(sliced)                       # all months, like DATEADD looking outside the slicer
last = trend[trend["year_month"] == end]
mom = last["Delivered Sales MoM %"].iloc[0] if not last.empty else None
cards = st.columns(6)
for col, name in zip(cards, ["Total Sales", "Delivered Sales", "Orders", "Avg Order Value", "Return Rate"]):
    col.metric(name, fmt(name, m[name]))
cards[5].metric(f"MoM % ({end})", fmt("Delivered Sales MoM %", mom))

# --- Visuals ------------------------------------------------------------------------
left, right = st.columns(2)
with left:
    st.markdown("**Delivered sales by month**")
    shown = trend[trend["year_month"].between(start, end)]
    st.line_chart(shown, x="year_month", y="Delivered Sales", color=BLUE,
                  x_label="Month", y_label="Delivered sales (₹)")
with right:
    st.markdown("**Sales by category**")
    cat = by(in_range, product, "product_id", "category")
    st.bar_chart(cat, x="category", y="Total Sales", color=BLUE, horizontal=True,
                 x_label="Sales (₹)", y_label="Category")

left, right = st.columns(2)
with left:
    st.markdown("**Return rate by category**")
    st.bar_chart(cat.sort_values("Return Rate", ascending=False), x="category", y="Return Rate",
                 color=BLUE, horizontal=True, x_label="Return rate", y_label="Category")
with right:
    st.markdown("**Sales by region**")
    reg = by(in_range, city, "city", "region")
    st.bar_chart(reg, x="region", y="Total Sales", color=BLUE, horizontal=True,
                 x_label="Sales (₹)", y_label="Region")

with st.expander("See the numbers as a table"):
    table = cat.copy()
    for name in ["Total Sales", "Delivered Sales", "Avg Order Value", "Return Rate", "UPI Share"]:
        table[name] = table[name].map(lambda v, n=name: fmt(n, v))
    st.dataframe(table, width="stretch", hide_index=True)

with st.expander("The model: one fact, four dimensions"):
    st.dataframe(pd.DataFrame([{"table": n, "rows": len(df), "columns": ", ".join(df.columns)}
                               for n, df in model.items()]), width="stretch", hide_index=True)
