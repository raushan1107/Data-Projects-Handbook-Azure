# 🎓 BrightPath Student Success Hub (Azure SQL + Microsoft Fabric)

Finds students who are quietly giving up, while there is still time to help. An operational database is **mirrored** into Microsoft Fabric, classroom card taps arrive **live**, an explainable risk score joins the two, and mentors log what they did in an app whose data flows back into the report.

![Screenshot of the report](docs/screenshot.png)

## The problem
BrightPath's mentors find out that a student was struggling when the student drops out. Attendance is in the door system, scores and fees are in the admissions database, and nobody sees them together. By the time a term average looks bad, the student has been gone for weeks.

## Features
- **Mirroring**: Azure SQL tables appear in Fabric and stay up to date, with no pipeline to build
- **Live attendance**: a Python producer sends taps to a Fabric eventstream, signed in with Entra ID and no keys
- **Absence from missing data**: the door never says "absent", so it's worked out from the timetable
- **Explainable risk score**: points for low attendance, *dropping* attendance, low scores and overdue fees, each with its reason
- **Early warning**: catches 7 fading students whom a whole-term average misses
- **Closed loop**: mentors log actions to Azure SQL, and mirroring carries them back to the report
- **Governed sharing**: row-level security, so each mentor sees only their own students
- An **answer sheet** in pandas for both days, before and after the live lesson

## Architecture
```
Azure SQL: brightpath.hub ──mirroring──> hub_mirror ───────────┐
   ▲ usp_log_intervention                                      │
   │                                                           ▼
mentor_app.py <──reads──── hub_wh: usp_refresh_risk ──> student_risk + history ──> sm_success_hub ──> report
                                                               ▲                    (row-level security)
tap_in.py ──Entra ID──> eventstream ──> hub_eventhouse.attendance ──shortcut──> hub_lakehouse
                                              └──> KQL live dashboard
```

## Tech stack
Azure SQL Database · Microsoft Fabric (Mirroring, Eventstream, Eventhouse, Lakehouse shortcut, Warehouse, Real-Time Dashboard) · KQL · T-SQL · DAX · Power BI · Python · Streamlit

## Run it
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    macOS: source .venv/bin/activate
pip install -r requirements.txt
az login
cp .env.example .env
python make_data.py                  # the term's data
python expected.py                   # the answer sheet
python setup_hub.py                  # operational tables -> Azure SQL
python tap_in.py                     # today's lesson, live
streamlit run mentor_app.py          # the mentor's to-do list
```
The Fabric items (mirror, Eventhouse, eventstream, warehouse, model, report) are built as described on the project page.

## Results
| | |
|---|---|
| Students scored | 120: 14 High, 19 Medium, 5 Watch, 82 On track |
| Fading students that a term average misses | 7 |
| Absences found on the live lesson | 19 |

## A note on fairness
This score decides who gets a phone call, nothing else. It is a prompt for a conversation, not a judgement about a student. Mentors can see the reason for every point.

## What I learned
<!-- 3–5 bullets in your own words. Examples:
- Mirroring vs a pipeline: when I'd use each
- Why "absent" is harder to find than "present"
- What the last two weeks show that a whole-term average hides
- Why the app writes to Azure SQL and not to the warehouse -->

## Next steps
<!-- Which "Take it further" idea will you add? -->

---
Built while following [Build, Ship, Get Hired: The Data Projects Handbook](https://github.com/raushan1107) by Raushan Ranjan (MCT) · [RR Skillverse](https://rrskillverse.in)
