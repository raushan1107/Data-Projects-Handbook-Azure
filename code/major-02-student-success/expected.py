"""
expected.py - the answer sheet: every student's risk, worked out in pandas.

Run:  python expected.py        after make_data.py
It scores the term twice: on Friday 12 March, before today's lesson, and on Monday 15 March, after it.
The rules are the ones in warehouse/02_refresh_risk.sql.
"""

import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(errors="replace")
DATA = Path(__file__).parent / "data"
BEFORE, AFTER = date(2027, 3, 12), date(2027, 3, 15)


def register(as_of: date) -> pd.DataFrame:
    """One row per student per lesson they should have attended, with present = True or False."""
    students, sessions = pd.read_csv(DATA / "students.csv"), pd.read_csv(DATA / "sessions.csv")
    taps = pd.concat([pd.read_csv(DATA / "attendance_history.csv"), pd.read_csv(DATA / "live_lesson.csv")])
    seen = set(zip(taps.session_id, taps.student_id))
    r = students[["student_id", "batch_code"]].merge(sessions, on="batch_code")
    r["session_date"] = pd.to_datetime(r.session_date).dt.date
    r = r[r.session_date <= as_of]
    return r.assign(present=[pair in seen for pair in zip(r.session_id, r.student_id)])


def risk(as_of: date) -> pd.DataFrame:
    r = register(as_of)

    def pct(rows: pd.DataFrame) -> pd.Series:
        return rows.groupby("student_id").present.mean() * 100

    scores = pd.read_csv(DATA / "assessments.csv")
    scores = scores[pd.to_datetime(scores.taken_on).dt.date <= as_of]
    out = pd.read_csv(DATA / "students.csv").set_index("student_id")
    out["last_4w"] = pct(r[r.session_date > as_of - timedelta(days=28)])
    out["before_2w"] = pct(r[r.session_date <= as_of - timedelta(days=14)])
    out["last_2w"] = pct(r[r.session_date > as_of - timedelta(days=14)])
    out["whole_term"] = pct(r)
    out["avg_score"] = (100 * scores.score / scores.max_score).groupby(scores.student_id).mean()
    flags = {"low attendance": (out.last_4w < 75) * 2, "attendance dropping": (out.before_2w - out.last_2w >= 20 - 1e-9) * 2,
             "low scores": (out.avg_score < 50) * 2, "fees overdue": (out.fee_overdue_inr > 0) * 1}
    out["points"] = sum(flags.values())
    out["level"] = out.points.map(lambda p: "High" if p >= 4 else "Medium" if p >= 2 else "Watch" if p == 1 else "On track")
    out["reasons"] = [", ".join(name for name, f in flags.items() if f[i] > 0) for i in out.index]
    return out.reset_index()


if __name__ == "__main__":
    if not DATA.exists():
        raise SystemExit("Run 'python make_data.py' first.")
    mentors = pd.read_csv(DATA / "mentors.csv")
    levels = ["High", "Medium", "Watch", "On track"]
    before, after = risk(BEFORE), risk(AFTER)
    for label, r in (("BEFORE today's lesson (2027-03-12)", before), ("AFTER today's lesson (2027-03-15)", after)):
        print(f"{label}:  " + " · ".join(f"{lv} {(r.level == lv).sum()}" for lv in levels))

    print("\nEach mentor's list (2027-03-15)")
    for m in mentors.itertuples():
        mine = after[after.mentor_id == m.mentor_id]
        print(f"  {m.full_name:<16}{len(mine):>3} students   High {(mine.level == 'High').sum()}   Medium {(mine.level == 'Medium').sum()}")

    fading = after[after.reasons.str.contains("dropping")]
    n2_rule = (after.whole_term < 75) | (after.avg_score < 50)
    missed = fading[~n2_rule[fading.index]]
    print(f"\nAttendance dropping: {len(fading)} students. N2's rule (whole term below 75%, or scores below 50%) misses {len(missed)} of them:")
    for s in missed.itertuples():
        print(f"  {s.student_id} {s.full_name:<16} whole term {s.whole_term:5.1f}%   before {s.before_2w:5.1f}%   last two weeks {s.last_2w:5.1f}%   {s.level}")

    today = register(AFTER)
    today = today[(today.session_date == AFTER)]
    counts = today.groupby("batch_code").present.agg(["sum", "count"])
    print("\nToday's lesson: " + " · ".join(f"{b} {row['sum']}/{row['count']}" for b, row in counts.iterrows())
          + f"   ({(~today.present).sum()} missing)")
