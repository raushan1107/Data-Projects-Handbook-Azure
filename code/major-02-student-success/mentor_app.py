"""
mentor_app.py - the mentor's to-do list: see who needs you, act, and log it.

Run it with:  streamlit run mentor_app.py

It uses each store for what it's good at:
  reads the risk list from the Fabric warehouse  (analytical: scored from every lesson and test)
  writes the action to Azure SQL                 (operational: one small, safe transaction)
Mirroring then carries the action back to Fabric, and the next risk refresh shows it in the report.
"""

from contextlib import closing
from datetime import date

import pandas as pd
import streamlit as st

import hub_db

ACTIONS = ["Called", "Met in person", "Extra class booked", "Fee plan agreed"]
ICONS = {"High": "🔴", "Medium": "🟠", "Watch": "🟡"}

st.set_page_config(page_title="Student Success Hub", page_icon="🎓", layout="wide")
st.title("🎓 Student Success Hub")
st.caption("Who needs you today, why, and what has already been done.")


def run(store: str, sql: str, params: tuple = ()):
    """Run one statement and return a DataFrame, or None after showing a plain-words error."""
    try:
        with closing(hub_db.connect(store)) as conn:
            columns, rows = hub_db.query(conn, sql, params)
        return pd.DataFrame(rows, columns=columns)
    except Exception as exc:
        st.error(hub_db.friendly_error(exc))
        return None


mentors = run("azure", "SELECT mentor_id, full_name FROM hub.mentors ORDER BY mentor_id")
if mentors is None or mentors.empty:
    st.stop()
names = dict(zip(mentors["mentor_id"], mentors["full_name"]))
mentor_id = st.selectbox("I am", list(names), format_func=names.get)
st.caption("Demo only: a real app takes the mentor from their sign-in and never lets them choose.")

risk = run("fabric", """SELECT student_id, full_name, batch_code, risk_level, reasons, attendance_before_pct, attendance_2w_pct,
                               avg_score_pct, last_contact_on, as_of
                        FROM dbo.student_risk WHERE mentor_id = ? AND risk_points > 0
                        ORDER BY risk_points DESC, attendance_2w_pct, student_id""", (int(mentor_id),))
log = run("azure", """SELECT i.student_id, s.full_name, i.action, i.note, i.logged_on
                      FROM hub.interventions AS i JOIN hub.students AS s ON s.student_id = i.student_id
                      WHERE i.mentor_id = ? ORDER BY i.intervention_id DESC""", (int(mentor_id),))
if risk is None or log is None:
    st.stop()

todo, done = st.tabs([f"Needs attention ({len(risk)})", f"What I've done ({len(log)})"])
with todo:
    if risk.empty:
        st.success("Nobody on your list needs attention.")
    else:
        st.caption(f"Scored on {risk['as_of'].iloc[0]}. Actions you log appear here after the next refresh.")
    contacted = set(log["student_id"]) if not log.empty else set()
    for s in risk.itertuples():
        with st.container(border=True):
            tick = " · ✅ contacted" if s.student_id in contacted else ""
            st.markdown(f"{ICONS.get(s.risk_level, '')} **{s.full_name}** ({s.student_id}, {s.batch_code}) · {s.risk_level}{tick}")
            st.write(f"Why: {s.reasons}. Attendance {s.attendance_before_pct}% before, {s.attendance_2w_pct}% in the last "
                     f"two weeks. Average score {s.avg_score_pct}%.")
            with st.form(f"form_{s.student_id}", clear_on_submit=True):
                action = st.selectbox("What did you do?", ACTIONS, key=f"action_{s.student_id}")
                note = st.text_input("Short note", max_chars=500, key=f"note_{s.student_id}")
                if st.form_submit_button("Log it"):
                    if not note.strip():
                        st.warning("Write a short note, so the next person knows what was agreed.")
                    else:
                        ok = run("azure", "EXEC hub.usp_log_intervention ?, ?, ?, ?, ?",
                                 (s.student_id, int(mentor_id), action, note.strip(), date.today()))
                        if ok is not None:
                            st.success(f"Logged: {action} · {s.full_name}")
with done:
    if log.empty:
        st.info("Nothing logged yet.")
    else:
        st.dataframe(log, hide_index=True, width="stretch")
