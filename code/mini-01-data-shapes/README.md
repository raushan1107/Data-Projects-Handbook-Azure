# 🧭 ShopNest Data Shapes Explorer

A small Python + Streamlit app that takes a (fictional) online store's data export and shows, hands-on, the core ideas every data role starts with: the three shapes of data, file formats, row vs column storage, and transactional vs analytical workloads.

![Screenshot of the Data Shapes Explorer](docs/screenshot.png)

## The problem
ShopNest, an online home-and-kitchen store, sent its first data export: 50,000 orders as CSV, a product catalogue as nested JSON, and customer reviews as text files. Before choosing a database or a dashboard, the team needs to know what kind of data it actually has and how it should be stored for day-to-day operations versus reporting.

## Features
- Classifies every file as **structured**, **semi-structured** or **unstructured**, with the reason
- Converts the orders to **JSON Lines** and **Parquet**, then compares file size and read speed
- A **column-read race** showing why columnar formats win for analytics
- The same data answering a **transactional** question (one order by ID) and an **analytical** one (revenue by category)
- **Flattens nested JSON** into a table and splits variants into a child table

## Architecture
```
make_data.py ──> data/raw/   orders.csv · products.json · reviews/*.txt
                     │
                 shapes.py   classify · convert · race · OLTP lookup · OLAP summary · flatten
                     │
                 app.py      Streamlit page with four tabs
```

## Tech stack
Python 3.12 · pandas · PyArrow (Parquet) · Streamlit

## Run it locally
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    macOS: source .venv/bin/activate
pip install -r requirements.txt
python make_data.py      # creates data/ and prints the format comparison
streamlit run app.py
```

## What I learned
<!-- Write 3–5 bullets in your own words. Examples:
- The difference between structured, semi-structured and unstructured data, with an example of each
- Why Parquet is smaller and faster than CSV for analytical queries
- How an OLTP question differs from an OLAP question on the same data -->

## Next steps
<!-- Which "Take it further" idea will you add? -->

---
Built while following [Build, Ship, Get Hired: The Data Projects Handbook](https://github.com/raushan1107) by Raushan Ranjan (MCT) · [RR Skillverse](https://rrskillverse.in)
