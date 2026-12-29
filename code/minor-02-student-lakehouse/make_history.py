"""
make_history.py - three months of BrightPath class records, as the systems export them.

Run:  python make_history.py   ->  data/bronze/
  courses.csv                      6 courses
  students.csv                     240 students (with duplicates and messy cities/emails)
  attendance/attendance_2027-01.csv, -02, -03   one row per student per class session
                                   ("present" written six different ways, a few unknown students)
  assessments.jsonl                one JSON document per submission (missing scores, impossible
                                   scores, and resubmissions)
These become the BRONZE layer of the lakehouse: kept exactly as received.
"""

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "data" / "bronze"
rng = random.Random(2027)

COURSES = [  # course_code, course_name, class weekdays (0 = Monday)
    ("DA-201", "Data Analytics with Excel and SQL", (0, 3)),
    ("DE-301", "Data Engineering on Azure", (1, 4)),
    ("PBI-101", "Power BI Fundamentals", (2, 5)),
    ("SQL-101", "SQL Foundations", (0, 2)),
    ("PY-101", "Python for Data", (1, 3)),
    ("DP-900", "Azure Data Fundamentals", (4, 5)),
]
CITIES = ["Pune", "Noida", "Bengaluru", "Hyderabad", "Chennai", "Kolkata", "Jaipur", "Lucknow"]
FIRST = ["Aarav", "Diya", "Kabir", "Meera", "Rohan", "Sana", "Ishaan", "Ananya", "Vihaan", "Fatima",
         "Arjun", "Neha", "Kiran", "Pooja", "Rahul", "Zoya", "Aditya", "Riya", "Farhan", "Tanvi"]
LAST = ["Sharma", "Iyer", "Khan", "Reddy", "Das", "Gupta", "Nair", "Joshi", "Patel", "Singh", "Verma", "Pillai"]
YES = ["Y", "y", "Yes", "1"]
NO = ["N", "n", "No", "0"]


def sessions(weekdays) -> list[date]:
    d, out = date(2027, 1, 4), []
    while d <= date(2027, 3, 31):
        if d.weekday() in weekdays:
            out.append(d)
        d += timedelta(days=1)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "attendance").mkdir(exist_ok=True)

    with (OUT / "courses.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["course_code", "course_name", "class_days"])
        for code, name, days in COURSES:
            w.writerow([code, name, "/".join("Mon Tue Wed Thu Fri Sat".split()[d] for d in days)])

    students = []
    for i in range(1, 241):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        students.append({
            "student_id": f"S{i:04d}", "full_name": f"{first} {last}",
            "email": f"{first.lower()}.{last.lower()}{i}@example.com",
            "city": rng.choice(CITIES), "course_code": COURSES[(i - 1) % len(COURSES)][0],
            "joined_on": (date(2026, 12, 1) + timedelta(days=rng.randrange(31))).isoformat(),
            "habit": rng.choice([0.95] * 6 + [0.85] * 3 + [0.6]),   # how often they turn up
            "skill": rng.choice([0.85] * 5 + [0.7] * 4 + [0.4]),   # how well they score
        })
    rows = []
    for s in students:
        city = s["city"]
        roll = rng.random()
        if roll < 0.08:
            city = city.upper()
        elif roll < 0.16:
            city = f"  {city.lower()} "
        email = s["email"].upper() if rng.random() < 0.05 else s["email"]
        rows.append([s["student_id"], s["full_name"], email, city, s["course_code"], s["joined_on"]])
    rows += [rows[i] for i in rng.sample(range(len(rows)), 6)]           # 6 exact duplicates (exported twice)
    rng.shuffle(rows)
    with (OUT / "students.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["student_id", "full_name", "email", "city", "course_code", "joined_on"])
        w.writerows(rows)

    by_month = {1: [], 2: [], 3: []}
    for code, _, days in COURSES:
        members = [s for s in students if s["course_code"] == code]
        for d in sessions(days):
            for s in members:
                present = rng.random() < s["habit"]
                by_month[d.month].append([d.isoformat(), code, s["student_id"], rng.choice(YES if present else NO)])
            if rng.random() < 0.05:                                        # someone not on the register
                by_month[d.month].append([d.isoformat(), code, f"S{rng.randrange(900, 999):04d}", "Y"])
    for month, recs in by_month.items():
        with (OUT / "attendance" / f"attendance_2027-{month:02d}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["session_date", "course_code", "student_id", "present"])
            w.writerows(recs)

    subs = []
    for s in students:
        for k, (name, max_score, due) in enumerate([("Quiz 1", 20, "2027-01-29"), ("Quiz 2", 20, "2027-02-26"),
                                                     ("Project", 100, "2027-03-26")]):
            if rng.random() < 0.06:
                score = None                                               # not submitted
            else:
                score = max(0, min(max_score, round(rng.gauss(s["skill"], 0.12) * max_score)))
            doc = {"student_id": s["student_id"], "course_code": s["course_code"], "assessment": name,
                   "score": score, "max_score": max_score, "submitted_on": due,
                   "grader": {"name": rng.choice(["Asha", "Imran", "Kavya"]), "auto": name != "Project"}}
            subs.append(doc)
            if score is not None and rng.random() < 0.05:                  # resubmitted later: the later one counts
                subs.append({**doc, "score": min(max_score, score + rng.randint(1, 4)),
                             "submitted_on": (date.fromisoformat(due) + timedelta(days=2)).isoformat()})
    for doc in rng.sample(subs, 4):                                        # typos: score above the maximum
        doc["score"] = doc["max_score"] * 10
    with (OUT / "assessments.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for doc in subs:
            f.write(json.dumps(doc) + "\n")

    n_att = sum(len(v) for v in by_month.values())
    print(f"data/bronze: {len(COURSES)} courses · {len(rows)} student rows · {n_att:,} attendance rows · "
          f"{len(subs)} assessment documents")


if __name__ == "__main__":
    main()
