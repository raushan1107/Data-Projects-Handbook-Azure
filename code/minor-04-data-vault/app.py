"""
app.py - the Careers Data Vault: one database, four people, four different views.

Run it with:  streamlit run app.py
Every database call lives in vault.py; this file only arranges the page.
"""

from contextlib import closing

import pandas as pd
import streamlit as st

import expected
import vault
import vault_data

st.set_page_config(page_title="Careers Data Vault", page_icon="🔐", layout="wide")
st.title("🔐 RR Skillverse Careers Data Vault")
st.caption("Candidate data that recruiters, analysts and the placement team all use, each seeing only what their job needs.")

try:
    settings = vault.get_settings()
except RuntimeError as exc:
    st.error(str(exc))
    st.stop()

WHO = {
    "pt_priya": "Priya · placement team · sees everything",
    "rec_ananya": "Ananya · recruiter for TechNova",
    "rec_vikram": "Vikram · recruiter for FinEdge and GreenCart",
    "an_rahul": "Rahul · analyst · counts and trends only",
}


def table(columns, rows):
    st.dataframe(pd.DataFrame([list(r) for r in rows], columns=columns), hide_index=True, width="stretch")


def attempt(action):
    """Open a connection, run action(conn), show any error in plain words."""
    try:
        with closing(vault.connect()) as conn:
            return action(conn)
    except Exception as exc:
        st.error(vault.friendly_error(exc))
        return None


tab_eyes, tab_try, tab_labels = st.tabs(["1 · Same query, four people", "2 · Try to break the rules",
                                         "3 · Labels, policies and audit"])

# ---------------------------------------------------------------------------
# Tab 1: one SELECT, run as each demo user
# ---------------------------------------------------------------------------
with tab_eyes:
    user = st.radio("Look at the data as…", list(WHO), format_func=WHO.get, horizontal=True)
    what = st.radio("Table", ["dbo.candidates", "dbo.applications"], horizontal=True)
    sql = (f"SELECT {', '.join(expected.COLUMNS)} FROM dbo.candidates ORDER BY candidate_id" if what == "dbo.candidates"
           else "SELECT application_id, candidate_id, company_id, role_title, applied_on, stage "
                "FROM dbo.applications ORDER BY application_id")
    st.code(sql, language="sql")
    if st.button(f"▶ Run as {user}", type="primary"):
        result = attempt(lambda conn: vault.run_as(conn, user, sql))
        if result:
            table(*result)
            want = len(expected.visible_candidates(user) if what == "dbo.candidates" else expected.visible_applications(user))
            st.caption(f"{len(result[1])} row(s). The answer sheet (expected.py) says {want}."
                       + (" ✓" if len(result[1]) == want else " ✗ check security.sql"))
    st.info("The query is identical every time. The **database** decides which rows (row-level security) "
            "and which values (dynamic data masking) each person gets. The app has no `WHERE recruiter = …`.")

# ---------------------------------------------------------------------------
# Tab 2: each trial runs one statement as a demo user
# ---------------------------------------------------------------------------
TRIALS = [
    ("rec_ananya", "Move a FinEdge application (1003) to Interview: it isn't hers",
     "UPDATE dbo.applications SET stage = 'Interview' WHERE application_id = 1003;\nSELECT @@ROWCOUNT AS rows_changed;",
     "0 rows changed, and no error: the FILTER predicate hides the row, so the UPDATE never finds it."),
    ("rec_ananya", "Move her own application (1002) to Screening",
     "UPDATE dbo.applications SET stage = 'Screening' WHERE application_id = 1002;\nSELECT @@ROWCOUNT AS rows_changed;",
     "1 row changed: her company, her job."),
    ("rec_ananya", "Log an application for FinEdge (company 2)",
     "INSERT INTO dbo.applications (candidate_id, company_id, role_title, applied_on, stage)\n"
     "VALUES ('K002', 2, 'Data Analyst', '2027-02-10', 'Applied');",
     "Refused with an error: the BLOCK predicate (AFTER INSERT) stops rows she couldn't see afterwards."),
    ("rec_ananya", "Hand her own application (1002) over to MediSure (company 4)",
     "UPDATE dbo.applications SET company_id = 4 WHERE application_id = 1002;",
     "Refused: the BLOCK predicate (AFTER UPDATE) stops her moving a row out of her own view."),
    ("an_rahul", "Change a candidate's city",
     "UPDATE dbo.candidates SET city = 'Delhi' WHERE candidate_id = 'K001';",
     "Permission denied: analysts have SELECT only."),
    ("an_rahul", "Read the CTC column",
     "SELECT candidate_id, full_name, current_ctc_lpa FROM dbo.candidates WHERE candidate_id IN ('K006', 'K009');",
     "Masked: names show as Sxxxxx and Vxxxxx, CTC as 0.00."),
    ("an_rahul", "…but filter on it (the masking weak spot)",
     "SELECT candidate_id, full_name, current_ctc_lpa FROM dbo.candidates WHERE current_ctc_lpa >= 15;",
     "2 rows: K006 and K009. The values are masked, but the WHERE clause used the REAL numbers, so Rahul "
     "has learned who earns 15 LPA or more. Masking hides values on screen; it is not a lock. "
     "Sensitive columns need RLS, column permissions or encryption too."),
]
with tab_try:
    st.write("Each card runs one statement as a demo user. Predict the result first, then press the button.")
    for i, (who, label, trial_sql, lesson) in enumerate(TRIALS):
        with st.container(border=True):
            st.markdown(f"**{who}** · {label}")
            st.code(trial_sql, language="sql")
            if st.button("Try it", key=f"trial{i}"):
                try:
                    with closing(vault.connect()) as conn:
                        columns, rows = vault.run_as(conn, who, trial_sql)
                    st.write(f"✅ Allowed ({len(rows)} row(s) returned)")
                    if rows:
                        table(columns, rows)
                except Exception as exc:
                    st.write(vault.friendly_error(exc))
                st.caption(f"Why: {lesson}")
    st.caption("Trials change data. Run `python setup_vault.py` to reset everything.")

# ---------------------------------------------------------------------------
# Tab 3: the vault describing itself (system views), and the audit log
# ---------------------------------------------------------------------------
with tab_labels:
    questions = vault.load_named("inspect.sql")
    title = st.selectbox("Ask the database about its own security", list(questions))
    st.code(questions[title], language="sql")
    if st.button("▶ Run as yourself (admin)"):
        result = attempt(lambda conn: vault.run_query(conn, questions[title]))
        if result:
            table(*result)
            st.caption(f"{len(result[1])} row(s)")
    st.caption(f"Data: {len(vault_data.CANDIDATES)} fictional candidates. Server: `{settings['server']}`")
