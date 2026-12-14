"""
app.py - the Data Shapes Explorer web page.

Run it with:  streamlit run app.py
Streamlit re-runs this file top to bottom on every click. All the real work
happens in shapes.py; this file only arranges it on the page.
"""

import streamlit as st

import shapes

st.set_page_config(page_title="ShopNest Data Shapes Explorer", page_icon="🧭", layout="wide")
st.title("🧭 ShopNest Data Shapes Explorer")
st.caption("One client export, three shapes of data, three file formats, two kinds of workload.")

# ---------------------------------------------------------------------------
# Make sure the data exists (first run, or after someone deleted data/)
# ---------------------------------------------------------------------------
if not (shapes.RAW / "orders.csv").exists():
    with st.spinner("Generating ShopNest's export (first run only)…"):
        shapes.make_dataset()


@st.cache_data
def orders_table():
    """Load once and reuse on every rerun. 50,000 rows is quick, but not free."""
    return shapes.load_orders()


tab_shapes, tab_formats, tab_workloads, tab_json = st.tabs(
    ["1 · Three shapes", "2 · Format race", "3 · OLTP vs OLAP", "4 · Flatten JSON"])

# ---------------------------------------------------------------------------
# Tab 1: structured, semi-structured, unstructured
# ---------------------------------------------------------------------------
with tab_shapes:
    st.subheader("What did ShopNest send us?")
    st.dataframe(shapes.list_raw_files(), hide_index=True, width="stretch")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("**Structured** · `orders.csv`")
        st.dataframe(orders_table().head(8), hide_index=True)
    with col2:
        st.markdown("**Semi-structured** · `products.json`")
        st.json(shapes.load_products_json()[:2], expanded=2)
    with col3:
        st.markdown("**Unstructured** · `reviews/*.txt`")
        for path in sorted((shapes.RAW / "reviews").glob("*.txt"))[:4]:
            st.info(path.read_text(encoding="utf-8"), icon="💬")

# ---------------------------------------------------------------------------
# Tab 2: CSV vs JSON Lines vs Parquet
# ---------------------------------------------------------------------------
with tab_formats:
    st.subheader("The same 50,000 orders, stored three ways")
    st.write("Select **Run the race** to convert the CSV and time how fast each format reads back.")
    if st.button("🏁 Run the race", type="primary"):
        results = shapes.convert_orders()
        st.dataframe(results, hide_index=True)
        st.bar_chart(results, x="format", y="size_kb", horizontal=True)

        st.markdown("**Now read only 3 of the 10 columns** (what most analytics queries do):")
        st.dataframe(shapes.column_read_race(), hide_index=True, width="stretch")
        orders_table.clear()  # the Parquet file now exists; reload from it next time

# ---------------------------------------------------------------------------
# Tab 3: transactional vs analytical
# ---------------------------------------------------------------------------
with tab_workloads:
    orders = orders_table()
    left, right = st.columns(2)
    with left:
        st.subheader("Transactional (OLTP)")
        st.caption("A customer asks: *where is my order?* One record, found by its key, right now.")
        order_id = st.text_input("Order ID", value="SN100042")
        found = shapes.transactional_lookup(orders, order_id)
        if found.empty:
            st.warning("No order with that ID. Try SN100001 to SN150000.")
        else:
            st.dataframe(found.T.astype(str).rename(columns=lambda _: "value"), width="stretch")
    with right:
        st.subheader("Analytical (OLAP)")
        st.caption("A manager asks: *which category earns most?* Every row scanned, few columns, one summary.")
        by = st.selectbox("Group revenue by", ["category", "city", "payment_method"])
        summary = shapes.analytical_summary(orders, by)
        st.dataframe(summary, hide_index=True, width="stretch")
        st.bar_chart(summary, x=by, y="revenue_inr")

# ---------------------------------------------------------------------------
# Tab 4: nested JSON -> flat table
# ---------------------------------------------------------------------------
with tab_json:
    products = shapes.load_products_json()
    st.subheader("Flattening semi-structured data")
    st.write("Each product document can have different attributes. Flattening turns every key we "
             "have ever seen into a column, so products without that key get an empty cell.")
    flat = shapes.flatten_products(products)
    st.dataframe(flat, hide_index=True, width="stretch")
    empty = int(flat.isna().sum().sum())
    st.metric("Empty cells created by flattening", empty,
              help="This is why flexible data is often kept as JSON, or split into separate tables.")
    st.markdown("**Variants as their own table** (one row per size, linked by `product_id`):")
    st.dataframe(shapes.explode_variants(products), hide_index=True)
