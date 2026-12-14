"""
app.py - the BrightPath Enrolment Database explorer.

Run it with:  streamlit run app.py
All the SQL and database work happens in db.py and the sql/ folder.
This file only puts it on a page.
"""

import sqlite3

import pandas as pd
import streamlit as st

import db

st.set_page_config(page_title="BrightPath Enrolment DB", page_icon="🗃️", layout="wide")
st.title("🗃️ BrightPath Enrolment Database")
st.caption("From a messy spreadsheet to a relational database you can trust.")

# ---------------------------------------------------------------------------
# Build the database on first run (or when the user asks)
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Database")
    rebuild = st.button("🔄 Rebuild from spreadsheet",
                        help="Deletes brightpath.db and builds it again from data/enrolments_flat.csv")
if rebuild or not db.DB_PATH.exists() or "report" not in st.session_state:
    st.session_state.report = db.build_database()
report = st.session_state.report
with st.sidebar:
    for table, n in report["counts"].items():
        st.metric(table, n)


def show(sql: str, params: tuple = ()):
    """Run a SELECT and show the result as a table (or the error, in plain words)."""
    try:
        columns, rows = db.run_query(sql, params)
        st.dataframe(pd.DataFrame(rows, columns=columns), hide_index=True, width="stretch")
        st.caption(f"{len(rows)} row(s)")
    except sqlite3.OperationalError as exc:
        if "readonly" in str(exc):
            st.error("This box is read-only: it only runs SELECT queries. Try tab 4 to see changes and rules.")
        else:
            st.error(f"SQL error: {exc}")
    except sqlite3.ProgrammingError as exc:
        st.error(f"Run one statement at a time. ({exc})")


tab_flat, tab_model, tab_sql, tab_rules = st.tabs(
    ["1 · The messy spreadsheet", "2 · Normalised tables", "3 · Ask in SQL", "4 · Rules and transactions"])

# ---------------------------------------------------------------------------
# Tab 1: why the spreadsheet hurts
# ---------------------------------------------------------------------------
with tab_flat:
    flat = pd.DataFrame(db.read_flat_rows())
    st.subheader("What admissions keeps today: one wide sheet")
    st.dataframe(flat, hide_index=True, width="stretch")
    st.write(f"**{len(flat)} rows × {len(flat.columns)} columns.** The course name, fee, trainer and "
             "batch dates are typed again on every row, so they can drift apart. We found:")
    for problem in report["problems"]:
        st.warning(problem, icon="🧩")

# ---------------------------------------------------------------------------
# Tab 2: the tables and how they relate
# ---------------------------------------------------------------------------
with tab_model:
    st.subheader("Five tables, one fact in one place")
    st.graphviz_chart("""
        digraph {
          rankdir=LR; node [shape=record, fontsize=11, fontname="Helvetica"];
          students   [label="{students|🔑 student_id\\lfull_name\\lemail (unique)\\lcity\\l}"];
          enrolments [label="{enrolments|🔑 enrolment_id\\l🔗 student_id\\l🔗 batch_code\\lenrolled_on\\lamount_paid_inr\\lstatus\\l}"];
          batches    [label="{batches|🔑 batch_code\\l🔗 course_code\\l🔗 trainer_id\\lstart_date\\lmode\\l}"];
          courses    [label="{courses|🔑 course_code\\lcourse_name\\lduration_weeks\\lfee_inr\\l}"];
          trainers   [label="{trainers|🔑 trainer_id\\lfull_name (unique)\\l}"];
          students -> enrolments [label="1 : many"];
          batches  -> enrolments [label="1 : many"];
          courses  -> batches    [label="1 : many"];
          trainers -> batches    [label="1 : many"];
        }""")
    table = st.selectbox("Look inside a table", list(report["counts"]))
    show(f"SELECT * FROM {table}")  # safe: the name comes from our own list, not from typing

# ---------------------------------------------------------------------------
# Tab 3: named questions + a free query box
# ---------------------------------------------------------------------------
with tab_sql:
    queries = db.load_queries()
    title = st.selectbox("Pick a question admissions asks", list(queries))
    sql = st.text_area("SQL (edit it, or write your own SELECT)", value=queries[title], height=200, key=title)
    if st.button("▶ Run query", type="primary"):
        show(sql)
        with st.expander("How did the database run it? (query plan)"):
            try:
                for step in db.query_plan(sql):
                    st.code(step, language=None)
                st.caption("SCAN = read every row. SEARCH … USING INDEX = jump straight to matching rows.")
            except sqlite3.Error as exc:
                st.write(f"No plan: {exc}")

# ---------------------------------------------------------------------------
# Tab 4: constraints and transactions
# ---------------------------------------------------------------------------
with tab_rules:
    left, right = st.columns(2)
    with left:
        st.subheader("Constraints: try to break the rules")
        st.caption("Each insert below breaks one rule from schema.sql. Nothing is saved either way.")
        for label, bad_sql in db.BAD_INSERTS.items():
            with st.container(border=True):
                st.markdown(f"**{label}**")
                st.code(bad_sql, language="sql")
                if st.button("Try it", key=label):
                    st.write(db.try_bad_insert(bad_sql))
    with right:
        st.subheader("Transactions: all or nothing")
        st.caption("Enrol Riya in the March Data Analytics batch and record her payment: two steps, one transaction.")
        email, batch = "riya.kapoor@example.com", "DA-201-MAR"
        crash = st.toggle("💥 Simulate a crash between the two steps", value=True)
        if st.button("Enrol and pay ₹18,000"):
            st.write(db.enrol_with_payment(email, batch, 18000, fail_halfway=crash))
        st.metric(f"Riya's enrolments in {batch}", db.count_enrolments(email, batch))
        st.caption("With the crash on, this stays 0: the first step was rolled back. "
                   "Turn it off and it becomes 1. Press it again and UNIQUE stops a second copy.")
