# 💼 RR Skillverse Careers · Job Board on Cosmos DB

A job board whose jobs and candidate profiles are **JSON documents** in **Azure Cosmos DB for NoSQL** (free tier). It matches candidates to jobs, records applications safely with ETags, and shows the **request-unit (RU)** cost of every read so you can see why the partition key matters.

![Screenshot of the app](docs/screenshot.png)

## The problem
Every employer describes a job differently: internships have stipends, contracts have day rates, some roles list office days, others perks. A fixed table schema kept needing new nullable columns. The careers team wants flexible documents, fast lookups by city, and a predictable bill.

## Features
- **Schema-flexible documents**: a field report shows which fields appear in how many jobs
- **Partition key `/city`**: compare a point read, a single-partition query and a cross-partition query, with their RU cost
- **Candidate matching** with `ARRAY_CONTAINS` and `EXISTS` sub-queries over arrays
- **Applications with optimistic concurrency** (ETags, retry on HTTP 412)
- **RU meter** for the session
- **Keyless sign-in** with Microsoft Entra ID and a Cosmos DB data-plane role

## Architecture
```
data/jobs.json, profiles.json ──seed.py──> Cosmos DB for NoSQL (free tier)
                                             database careers
                                             ├─ container jobs      (pk /city)
                                             └─ container profiles  (pk /id)
app.py (Streamlit) ──cosmos_store.py──Entra ID token──┘
```

## Tech stack
Python 3.12 · Azure Cosmos DB for NoSQL · azure-cosmos · azure-identity · Streamlit

## Run it
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    macOS: source .venv/bin/activate
pip install -r requirements.txt
az login
cp .env.example .env        # then fill in your account URI
python seed.py              # prints items loaded and RU spent
streamlit run app.py
```

## What I learned
<!-- 3–5 bullets in your own words. Examples:
- Why a point read costs about 1 RU and a cross-partition query costs more
- How I chose the partition key, and what a bad one (like /type) would do
- Why my "apply" is two writes and not one transaction
- The five consistency levels, and which one Cosmos DB uses by default -->

## Next steps
<!-- Which "Take it further" idea will you add? -->

---
Built while following [Build, Ship, Get Hired: The Data Projects Handbook](https://github.com/raushan1107) by Raushan Ranjan (MCT) · [RR Skillverse](https://rrskillverse.in)
