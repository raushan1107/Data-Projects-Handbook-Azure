# 🔐 RR Skillverse Careers Data Vault (Azure SQL security)

Candidate data that three teams share, protected **inside the database**: recruiters see only their own companies' candidates, analysts see every row with personal details masked, and the placement team sees everything. Sensitive columns are labelled, and every read of them can be audited.

![Screenshot of the app](docs/screenshot.png)

## The problem
RR Skillverse Careers places learners with hiring companies. One table holds names, phone numbers, birth dates, PAN numbers and salaries. Recruiters from partner companies, internal analysts and the placement team all need it, but nobody should see more than their job needs, and India's Digital Personal Data Protection Act expects that to be enforced, not just promised.

## Features
- **Dynamic data masking** in the table definition: names, emails, phones, PAN, birth dates and CTC
- **Column-level UNMASK**: recruiters see name, email and phone (they must call people), never PAN or salary
- **Row-level security**: a filter predicate hides other companies' applications and candidates; block predicates stop writes outside your own rows
- **Roles** with least privilege: `placement_team`, `recruiter`, `analyst`
- **Sensitivity classification** (Data Discovery & Classification) on every personal column
- **Auditing** to a storage account, read back with `sys.fn_get_audit_file`
- A Streamlit app that runs the **same query as four people** and compares the result with an answer sheet

## Architecture
```
app.py ──vault.py──Entra ID──> Azure SQL: careers_vault
                                 ├─ dbo.candidates   (masked columns, classified)
                                 ├─ dbo.applications (RLS filter + block)
                                 ├─ sec.recruiter_companies + predicate functions
                                 └─ roles: placement_team · recruiter · analyst ──> audit log (Storage)
```

## Tech stack
Azure SQL Database · T-SQL (DDM, RLS, DCL, classification) · Auditing · Python 3.12 · Streamlit

## Run it
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    macOS: source .venv/bin/activate
pip install -r requirements.txt
az login
cp .env.example .env          # your M3 server, database careers_vault
python setup_vault.py         # builds everything and checks what each user sees
python expected.py            # the answer sheet
streamlit run app.py
```

## What I learned
<!-- 3–5 bullets in your own words. Examples:
- Why masking alone is not security (the WHERE clause trick)
- The difference between a filter predicate (silent) and a block predicate (an error)
- Why security belongs in the database and not in the app
- What classification adds on top of masking -->

## Next steps
<!-- Which "Take it further" idea will you add? -->

---
Built while following [Build, Ship, Get Hired: The Data Projects Handbook](https://github.com/raushan1107) by Raushan Ranjan (MCT) · [RR Skillverse](https://rrskillverse.in)
