"""
app.py - BrightPath's enrolment database, now on Azure SQL Database.

Run it with:  streamlit run app.py
Every database call lives in azure_sql.py; this file only arranges the page.
"""

from contextlib import closing

import pandas as pd
import streamlit as st

import azure_sql

st.set_page_config(page_title="BrightPath on Azure SQL", page_icon="☁️", layout="wide")
st.title("☁️ BrightPath Enrolments on Azure SQL Database")
st.caption("The M2 database, moved to a managed cloud service: same design, new home.")

try:
    settings = azure_sql.get_settings()
except RuntimeError as exc:
    st.error(str(exc))
    st.stop()


def table(columns, rows):
    st.dataframe(pd.DataFrame([list(r) for r in rows], columns=columns), hide_index=True, width="stretch")


def attempt(action):
    """Open a connection, run action(conn), show any error in plain words."""
    try:
        with closing(azure_sql.connect()) as conn:
            return action(conn)
    except Exception as exc:
        st.error(azure_sql.friendly_error(exc))
        return None


tab_where, tab_sql, tab_proc, tab_roles = st.tabs(
    ["1 · Where is my data?", "2 · Ask in T-SQL", "3 · Stored procedure", "4 · Roles and permissions"])

# ---------------------------------------------------------------------------
# Tab 1: prove we're talking to Azure, and which tier
# ---------------------------------------------------------------------------
with tab_where:
    st.write(f"**Server:** `{settings['server']}`  ·  **Database:** `{settings['database'] or '(from connection string)'}`")
    if st.button("🔌 Connect and look around", type="primary"):
        with st.spinner("Connecting… (up to a minute if the database was paused)"):
            result = attempt(lambda conn: (
                azure_sql.run_query(conn, "SELECT @@VERSION"),
                azure_sql.run_query(conn, azure_sql.load_queries()["Q10 · Which database am I connected to, and which tier is it?"]),
                azure_sql.run_query(conn, azure_sql.load_queries()["Q9 · Every table and how many rows it has (the system catalogue)"]),
            ))
        if result:
            version, facts, counts = result
            st.success("Connected with your Microsoft Entra identity. No password anywhere.")
            st.code(version[1][0][0].splitlines()[0], language=None)
            table(*facts)
            table(*counts)
            st.caption("Edition GeneralPurpose with a service objective starting GP_S_ means serverless: "
                       "Azure runs, patches and backs up the server, and compute pauses when idle (PaaS).")

# ---------------------------------------------------------------------------
# Tab 2: named T-SQL questions, run as the read-only demo user
# ---------------------------------------------------------------------------
with tab_sql:
    queries = azure_sql.load_queries()
    title = st.selectbox("Pick a question", list(queries))
    sql = st.text_area("T-SQL (edit it, or write your own)", value=queries[title], height=200, key=title)
    st.caption("Runs as **demo_reader**, a member of the report_reader role: it can read everything and change nothing.")
    if st.button("▶ Run as demo_reader", type="primary"):
        result = attempt(lambda conn: azure_sql.run_as(conn, "demo_reader", sql))
        if result:
            table(*result)
            st.caption(f"{len(result[1])} row(s)")

# ---------------------------------------------------------------------------
# Tab 3: the stored procedure, called by a clerk
# ---------------------------------------------------------------------------
with tab_proc:
    st.write("Enrol a student through `dbo.usp_enrol_student`, as **demo_clerk**. "
             "The clerk has no rights on any table, only EXECUTE on this procedure.")
    col1, col2, col3 = st.columns(3)
    email = col1.text_input("Student email", "riya.kapoor@example.com")
    batch = col2.text_input("Batch code", "DA-201-MAR")
    amount = col3.number_input("Amount paid (₹)", value=18000, step=500)
    st.caption("Try a negative amount: step 1 (insert) succeeds, step 2 (payment) breaks a CHECK rule, "
               "and the whole transaction rolls back. Try the same enrolment twice: UNIQUE refuses it.")
    if st.button("📝 Enrol"):
        result = attempt(lambda conn: azure_sql.enrol(conn, email, batch, int(amount)))
        if result:
            st.success("Committed.")
            table(*result)

# ---------------------------------------------------------------------------
# Tab 4: what each role can and can't do
# ---------------------------------------------------------------------------
TRIALS = [
    ("demo_reader", "Read the students table", "SELECT TOP (3) full_name, city FROM dbo.students"),
    ("demo_reader", "Delete a student", "DELETE FROM dbo.students WHERE email = 'riya.kapoor@example.com'"),
    ("demo_reader", "Switch back to admin with a plain REVERT", "REVERT"),
    ("demo_clerk", "Read the students table", "SELECT TOP (3) full_name, city FROM dbo.students"),
    ("demo_clerk", "Change a course fee directly", "UPDATE dbo.courses SET fee_inr = 1 WHERE course_code = 'DA-201'"),
]
with tab_roles:
    st.write("Each button runs one statement as a demo user. The database, not this app, decides.")
    for i, (user, label, trial_sql) in enumerate(TRIALS):
        with st.container(border=True):
            st.markdown(f"**{user}** · {label}")
            st.code(trial_sql, language="sql")
            if st.button("Try it", key=f"trial{i}"):
                try:
                    with closing(azure_sql.connect()) as conn:
                        columns, rows = azure_sql.run_as(conn, user, trial_sql)
                    st.write(f"✅ Allowed ({len(rows)} row(s) returned)")
                except Exception as exc:
                    st.write(azure_sql.friendly_error(exc))
