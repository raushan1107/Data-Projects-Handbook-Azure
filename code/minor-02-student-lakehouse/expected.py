"""
expected.py - the answer sheet: the silver and gold numbers the Fabric notebook should produce,
worked out with pandas on your laptop (same rules, no Spark needed).

Run:  python make_history.py   then   python expected.py
"""

import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd

BRONZE = Path(__file__).parent / "data" / "bronze"
AT_RISK_ATTENDANCE, AT_RISK_SCORE = 75.0, 50.0


def round_half_up(x: float, places: int = 1) -> float:
    """Spark's round() rounds 0.05 up; Python's round() doesn't always. Match Spark."""
    return float(Decimal(repr(x)).quantize(Decimal(10) ** -places, rounding=ROUND_HALF_UP))


def build() -> dict:
    courses = pd.read_csv(BRONZE / "courses.csv", dtype=str)
    students_raw = pd.read_csv(BRONZE / "students.csv", dtype=str)
    students = students_raw.assign(city=students_raw.city.str.strip().str.title(),
                                   email=students_raw.email.str.strip().str.lower()
                                   ).drop_duplicates("student_id")

    att_raw = pd.concat([pd.read_csv(p, dtype=str) for p in sorted((BRONZE / "attendance").glob("*.csv"))])
    flag = att_raw.present.str.strip().str.upper()
    att_raw = att_raw.assign(present=flag.map(lambda v: True if v in ("Y", "YES", "1") else False if v in ("N", "NO", "0") else None))
    known = att_raw.student_id.isin(students.student_id)
    attendance, orphans = att_raw[known], att_raw[~known]

    docs = [json.loads(line) for line in (BRONZE / "assessments.jsonl").read_text(encoding="utf-8").splitlines()]
    a_raw = pd.DataFrame([{**{k: v for k, v in d.items() if k != "grader"}, "grader_name": d["grader"]["name"]} for d in docs])
    valid = a_raw.score.isna() | ((a_raw.score >= 0) & (a_raw.score <= a_raw.max_score))
    assessments = (a_raw[valid].sort_values("submitted_on", ascending=False)
                   .drop_duplicates(["student_id", "assessment"]))
    assessments = assessments.assign(submitted=assessments.score.notna(),
                                     score_pct=assessments.score.fillna(0) * 100.0 / assessments.max_score)

    monthly = (attendance.assign(month=attendance.session_date.str[:7], p=attendance.present.astype(int))
               .groupby(["course_code", "month"])
               .agg(sessions=("session_date", "nunique"), attendance_pct=("p", "mean")).reset_index())
    monthly["attendance_pct"] = (monthly.attendance_pct * 100).map(round_half_up)

    att = attendance.assign(p=attendance.present.astype(int)).groupby("student_id").p.mean().mul(100).rename("attendance_pct")
    sc = assessments.groupby("student_id").agg(avg_score_pct=("score_pct", "mean"),
                                               missing_submissions=("submitted", lambda s: int((~s).sum())))
    gold = students[["student_id", "full_name", "city", "course_code"]].join(att, on="student_id").join(sc, on="student_id")
    low_att, low_score = gold.attendance_pct < AT_RISK_ATTENDANCE, gold.avg_score_pct < AT_RISK_SCORE
    gold = gold.assign(at_risk=low_att | low_score,
                       risk_reason=[("attendance and scores" if a and s else "attendance" if a else "scores" if s else None)
                                    for a, s in zip(low_att, low_score)])
    gold["attendance_pct"] = gold.attendance_pct.map(round_half_up)
    gold["avg_score_pct"] = gold.avg_score_pct.map(round_half_up)

    return {"courses": courses, "students_raw": students_raw, "students": students, "attendance_raw": att_raw,
            "attendance": attendance, "orphans": orphans, "assessments_raw": a_raw, "invalid_scores": int((~valid).sum()),
            "assessments": assessments, "gold_monthly": monthly, "gold_students": gold}


if __name__ == "__main__":
    if not BRONZE.exists():
        raise SystemExit("Run 'python make_history.py' first.")
    r = build()
    print("BRONZE  courses", len(r["courses"]), "· students", len(r["students_raw"]), "· attendance",
          len(r["attendance_raw"]), "· assessments", len(r["assessments_raw"]))
    print("SILVER  silver_students", len(r["students"]), "· silver_attendance", len(r["attendance"]),
          f"({len(r['orphans'])} unknown-student rows left out) · silver_assessments", len(r["assessments"]),
          f"({r['invalid_scores']} impossible scores left out)")
    print("\nGOLD  gold_attendance_monthly")
    print(r["gold_monthly"].to_string(index=False))
    g = r["gold_students"]
    print("\nGOLD  gold_student_progress:", len(g), "students,", int(g.at_risk.sum()), "at risk")
    print(g.groupby("course_code").agg(students=("student_id", "count"), at_risk=("at_risk", "sum")).to_string())
    print("\nRisk reasons:", g.risk_reason.value_counts().to_dict())
