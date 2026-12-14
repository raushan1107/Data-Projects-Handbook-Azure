"""
app.py - ShopNest Storage Locker: blobs, a data lake, tiers, SAS links and a key-value table.

Run:  streamlit run app.py
"""

from datetime import datetime

import streamlit as st

import locker

st.set_page_config(page_title="ShopNest Storage Locker", page_icon="🗄️", layout="wide")
st.title("🗄️ ShopNest Storage Locker")
st.caption("Mini project 4 · Azure Blob Storage, Data Lake Storage Gen2 and Table storage")

try:
    settings = locker.get_settings()
    blobs, tables = locker.clients(settings)
except Exception as exc:  # missing .env, no az login, ...
    st.error(str(exc))
    st.stop()

where = "the Azurite emulator" if settings["connection_string"] else f"storage account **{settings['account']}**"
st.info(f"Connected to {where}.")

t1, t2, t3, t4, t5 = st.tabs(["1 · Upload and browse", "2 · Access tiers", "3 · Share a file",
                              "4 · Delivery zones (Table)", "5 · Flat vs hierarchical"])

# --- 1. Upload ---------------------------------------------------------------
with t1:
    st.markdown("Upload ShopNest's export (from M1) into a **data-lake layout**: one folder per month.")
    if st.button("Upload ShopNest export", type="primary"):
        try:
            with st.spinner("Uploading..."):
                done = locker.upload_all(blobs, settings["source"])
            skipped = [d for d in done if d["result"] != "uploaded"]
            st.success(f"Uploaded {len(done) - len(skipped)} files.")
            if skipped:
                st.warning(f"Skipped {len(skipped)} blobs that are in the Archive tier: "
                           "an offline blob can't be overwritten until it is rehydrated.")
        except FileNotFoundError as exc:
            st.error(str(exc))
    try:
        tree = locker.folder_tree(blobs, locker.LAKE)
    except Exception:
        tree = []
    if tree:
        left, right = st.columns(2)
        with left:
            st.markdown(f"**Container `{locker.LAKE}`**")
            st.code("\n".join(tree), language="text")
        with right:
            st.markdown("**Every blob, with its size and content type**")
            st.dataframe(locker.list_blobs(blobs, locker.LAKE), width="stretch", hide_index=True)
    else:
        st.caption("Nothing uploaded yet.")

# --- 2. Tiers ----------------------------------------------------------------
with t2:
    st.markdown("Our rule: this month and last stay **Hot**; 2 to 5 months old go **Cool**; "
                "older go **Archive** (cheapest to keep, but offline).")
    today = st.date_input("Pretend today is", datetime(2026, 12, 14))
    today = datetime(today.year, today.month, today.day)
    orders = locker.list_blobs(blobs, locker.LAKE, "bronze/shopnest/orders/") if tree else []
    if orders:
        plan = [{"blob": o["blob"].rsplit("/", 1)[-1], "now": o["tier"],
                 "rule says": locker.tier_plan(o["blob"], today)} for o in orders]
        st.dataframe(plan, width="stretch", hide_index=True)
        if st.button("Apply the rule"):
            try:
                changes = locker.apply_tiering(blobs, today)
                st.success(f"Changed the tier of {len(changes)} blobs.")
                st.dataframe(changes, width="stretch", hide_index=True)
            except Exception as exc:
                st.error(f"Couldn't change tiers: {exc}")
        pick = st.selectbox("Try to read a file", [o["blob"] for o in orders])
        if st.button("Read first line"):
            st.write(locker.try_read(blobs, locker.LAKE, pick))
    else:
        st.caption("Upload the export in tab 1 first.")

# --- 3. SAS ------------------------------------------------------------------
with t3:
    st.markdown("The containers are **private**. To let a courier partner download one product "
                "photo, create a link that can only **read** that one file and expires soon.")
    images = [b["blob"] for b in locker.list_blobs(blobs, locker.IMAGES)] if tree else []
    if images:
        pick = st.selectbox("Product image", images)
        minutes = st.slider("Link works for (minutes)", 5, 120, 30)
        if st.button("Create share link"):
            try:
                url = locker.share_link(blobs, settings, locker.IMAGES, pick, minutes)
                st.code(url, language="text")
                st.caption("Anyone with this link can read the file until it expires, so share it carefully.")
            except Exception as exc:
                st.error(f"Couldn't create the link: {exc}")
    else:
        st.caption("Upload the export in tab 1 first.")

# --- 4. Table storage ----------------------------------------------------------
with t4:
    st.markdown("Delivery zones are a perfect **key-value** job: look one up by its keys, "
                "fast and cheap. **PartitionKey** = state, **RowKey** = pincode.")
    if st.button("Load delivery zones"):
        st.success(f"Upserted {locker.load_zones(tables)} zones.")
    a, b, c = st.columns(3)
    with a:
        st.markdown("**Point lookup** (both keys)")
        state = st.text_input("State (PartitionKey)", "UttarPradesh")
        pin = st.text_input("Pincode (RowKey)", "201301")
        if st.button("Look up"):
            entity, ms = locker.zone_point_lookup(tables, state, pin)
            st.write(entity or "No zone with those keys.")
            st.caption(f"{ms} ms")
    with b:
        st.markdown("**Partition query** (one partition)")
        state2 = st.selectbox("State", sorted({z[0] for z in locker.ZONES}))
        if st.button("All zones in state"):
            rows, ms = locker.zones_in_state(tables, state2)
            st.dataframe(rows, width="stretch", hide_index=True)
            st.caption(f"{len(rows)} entities · {ms} ms")
    with c:
        st.markdown("**Filter on a property** (scans every partition)")
        if st.button("Zones without cash on delivery"):
            rows, ms = locker.zones_without_cod(tables)
            st.dataframe(rows, width="stretch", hide_index=True)
            st.caption(f"{len(rows)} entities · {ms} ms")

# --- 5. Namespace ------------------------------------------------------------
with t5:
    try:
        info = locker.account_info(blobs)
        st.write(info)
    except Exception as exc:
        st.caption(f"Couldn't read account information: {exc}")
    st.markdown("Rename the **reviews** folder. With a flat namespace each file is copied, then deleted. "
                "With a hierarchical namespace (Data Lake Gen2) it is **one** operation.")
    old, new = "bronze/shopnest/reviews/", "bronze/shopnest/customer_reviews/"
    current = [b["blob"] for b in locker.list_blobs(blobs, locker.LAKE, old)] if tree else []
    if not current:
        old, new = new, old
        current = [b["blob"] for b in locker.list_blobs(blobs, locker.LAKE, old)] if tree else []
    if current:
        st.markdown(f"Next rename: `{old}` → `{new}` ({len(current)} files inside)")
        if st.button("Rename the folder"):
            result = locker.rename_folder(blobs, settings, old, new)
            st.success(f"Renamed to `{new}`. {result['namespace'].capitalize()} namespace: "
                       f"{result['operations']} operations, {result['ms']} ms.")
    else:
        st.caption("Upload the export in tab 1 first.")
