"""
make_data.py - BrightPath's spring term: students, mentors, lessons, scores and door taps.

Run:  python make_data.py   ->  data/
  mentors.csv, batches.csv, students.csv, sessions.csv, assessments.csv    -> Azure SQL (setup_hub.py)
  attendance_history.csv   eight weeks of card taps at the classroom door   -> the Eventhouse
  live_lesson.csv          today's lesson: who taps in, and when            -> tap_in.py plays it live

The door only records students who TURN UP. Nobody sends an event that says "I'm absent", so
absence has to be worked out: a lesson took place, the student was in that batch, and there is no tap.
Everyone is fictional, and the seed keeps the data identical for every learner.
"""

import csv
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.stdout.reconfigure(errors="replace")      # some Windows terminals can't print every character
OUT = Path(__file__).parent / "data"
TERM_START, HISTORY_END, TODAY = date(2027, 1, 18), date(2027, 3, 12), date(2027, 3, 15)
FADE_FROM = date(2027, 3, 1)                  # ten students stop coming around here

MENTORS = [(1, "Asha Menon"), (2, "Imran Sheikh"), (3, "Kavya Rao"), (4, "Joseph Mathew"), (5, "Nidhi Saxena"), (6, "Omkar Kulkarni")]
BATCHES = [("DA-27A", "Data Analytics"), ("DE-27A", "Data Engineering"), ("PBI-27A", "Power BI"), ("DP-27A", "Azure Data Fundamentals")]
FIRST = ["Aarav", "Diya", "Kabir", "Meera", "Rohan", "Sana", "Ishaan", "Ananya", "Vihaan", "Fatima", "Arjun", "Neha", "Zoya", "Aditya", "Riya"]
LAST = ["Sharma", "Iyer", "Khan", "Reddy", "Das", "Gupta", "Nair", "Joshi", "Patel", "Singh", "Verma", "Pillai"]
TESTS = [("Test 1", 20, date(2027, 2, 5)), ("Test 2", 20, date(2027, 2, 26)), ("Mini project", 50, date(2027, 3, 10))]


def write(name: str, header: list[str], rows: list) -> None:
    OUT.mkdir(exist_ok=True)
    with (OUT / name).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
    print(f"data/{name:<24}{len(rows):>6,} rows")


def main(seed: int = 2027) -> None:
    rng = random.Random(seed)
    write("mentors.csv", ["mentor_id", "full_name", "email"],
          [(i, name, f"{name.split()[0].lower()}.mentor@example.com") for i, name in MENTORS])
    write("batches.csv", ["batch_code", "course_name", "room", "starts_at"],
          [(code, name, f"Room {i}", "10:00") for i, (code, name) in enumerate(BATCHES, 1)])

    # Four kinds of student. The interesting ones are "fading": fine all term, then they stop coming.
    kinds = ["steady"] * 88 + ["patchy"] * 12 + ["fading"] * 10 + ["struggling"] * 10
    rng.shuffle(kinds)
    students = []
    for i, kind in enumerate(kinds, 1):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        students.append({"id": f"B{i:04d}", "name": f"{first} {last}", "email": f"{first}.{last}{i}@example.com".lower(),
                         "phone": f"90000{20000 + i}", "batch": BATCHES[(i - 1) % 4][0], "mentor": (i - 1) // 4 % 6 + 1,
                         "due": rng.choice([5000, 8000, 12000]) if rng.random() < 0.12 else 0, "kind": kind})
    write("students.csv", ["student_id", "full_name", "email", "phone", "batch_code", "mentor_id", "fee_overdue_inr"],
          [(s["id"], s["name"], s["email"], s["phone"], s["batch"], s["mentor"], s["due"]) for s in students])

    days = [TERM_START + timedelta(days=n) for n in range((TODAY - TERM_START).days + 1)]
    lesson_days = [d for d in days if d.weekday() in (0, 2, 4)]                   # Monday, Wednesday, Friday
    write("sessions.csv", ["session_id", "batch_code", "session_date"],
          [(f"{code}-{d:%m%d}", code, d.isoformat()) for d in lesson_days for code, _ in BATCHES])

    def turns_up(s: dict, d: date) -> bool:
        chance = {"steady": 0.94, "patchy": 0.62, "struggling": 0.90, "fading": 0.96 if d < FADE_FROM else 0.25}[s["kind"]]
        return rng.random() < chance

    taps, live = [], []
    for d in lesson_days:
        for s in students:
            if not turns_up(s, d):
                continue
            late = rng.random() < 0.12
            seconds = rng.randint(301, 590) if late else rng.randint(5, 299)      # the lesson starts at second 300
            row = [f"{s['batch']}-{d:%m%d}", s["batch"], s["id"]]
            minutes_late = max(0, -(-(seconds - 300) // 60))                      # rounded up
            if d == TODAY:
                live.append([seconds, *row, minutes_late, "door"])
            else:
                when = datetime(d.year, d.month, d.day, 9, 55) + timedelta(seconds=seconds)
                taps.append([when.isoformat(timespec="seconds"), *row, minutes_late, "door"])
                if rng.random() < 0.02:                                           # tapped twice to be sure
                    taps.append([(when + timedelta(seconds=3)).isoformat(timespec="seconds"), *row, minutes_late, "door"])
    for d in lesson_days[4:24:5]:                                                 # a visitor's card, not a student
        taps.append([f"{d.isoformat()}T09:58:00", f"DA-27A-{d:%m%d}", "DA-27A", "V0001", 0, "door"])
    header = ["session_id", "batch_code", "student_id", "minutes_late", "device"]
    write("attendance_history.csv", ["event_time", *header], sorted(taps))
    write("live_lesson.csv", ["offset_s", *header], sorted(live))

    scores = []
    for s in students:
        level = {"steady": 0.76, "patchy": 0.66, "fading": 0.74, "struggling": 0.36}[s["kind"]]
        for name, top, day in TESTS:
            points = max(0, min(top, round(rng.gauss(level, 0.10) * top)))
            scores.append((len(scores) + 1, s["id"], name, points, top, day.isoformat()))
    write("assessments.csv", ["assessment_id", "student_id", "assessment", "score", "max_score", "taken_on"], scores)


if __name__ == "__main__":
    main()
