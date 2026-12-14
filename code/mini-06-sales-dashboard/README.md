# 📊 ShopNest Sales Dashboard (Power BI)

ShopNest's 50,000 order lines modelled as a **star schema** (one fact table, four dimensions), with **DAX measures** for sales, return rate, average order value and month-on-month growth, and a one-page **Power BI report** that managers can slice by month, category and region.

![Screenshot of the report](docs/screenshot.png)

## The problem
ShopNest's managers get a weekly spreadsheet with one giant tab and ask the same questions every Monday: which category sells most, are returns rising, how did this month compare with last? They need one page that answers those questions and that they can filter themselves.

## Features
- **Star schema**: `fact_sales` with `dim_date`, `dim_product`, `dim_city`, `dim_customer`
- A gap-free **date table** marked as the model's date table
- **DAX measures**: Total Sales, Delivered Sales, Orders, Return Rate, Avg Order Value, UPI Share, MoM %
- **Tested numbers**: `check_model.py` computes every card and visual in pandas, so the report can be checked
- A one-page report: cards, a trend line, category and region bars, slicers
- A Streamlit **twin** of the report for machines without Power BI Desktop

## Architecture
```
M1 orders.csv + products.json ──build_model.py──> model/*.csv (star schema)
                                                    │
                     Power BI Desktop: import, relationships, measures.dax, report
                     check_model.py: the numbers the report must show
                     app.py: the same report in Streamlit
```

## Tech stack
Power BI Desktop · DAX · Python 3.12 · pandas · Streamlit

## Run it
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    macOS: source .venv/bin/activate
pip install -r requirements.txt
python build_model.py       # writes model/*.csv
python check_model.py       # prints the numbers your report should show
streamlit run app.py        # the twin
```
Then open Power BI Desktop and follow the steps in the handbook to build `shopnest-sales.pbix`.

## What I learned
<!-- 3–5 bullets in your own words. Examples:
- Why a star schema beats one wide table for reporting
- The difference between a calculated column and a measure
- Why time intelligence needs a marked date table
- How I tested my report against numbers I computed separately -->

## Next steps
<!-- Which "Take it further" idea will you add? -->

---
Built while following [Build, Ship, Get Hired: The Data Projects Handbook](https://github.com/raushan1107) by Raushan Ranjan (MCT) · [RR Skillverse](https://rrskillverse.in)
