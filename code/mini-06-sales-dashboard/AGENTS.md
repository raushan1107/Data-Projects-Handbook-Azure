# Notes for AI coding assistants

Project: ShopNest sales dashboard. Builds a star schema from the M1 orders export, defines DAX measures for Power BI, and checks the expected numbers in pandas. A Streamlit "twin" of the report runs anywhere (DP-900 analytics and data visualization; a first step towards PL-300).

- Python 3.11+. Libraries pinned in `requirements.txt`: pandas, python-dotenv, streamlit. No cloud services.
- `build_model.py` writes `model/*.csv`: `fact_sales` plus `dim_date`, `dim_product`, `dim_city`, `dim_customer`. Relationships are one-to-many from each dimension to the fact, single direction.
- `measures.dax` and `check_model.measures()` must define the same measures in the same way. If you change one, change the other.
- `dim_date` must stay complete (every day of each year) so DAX time intelligence works.
- The Streamlit twin uses one colour per chart (`#257de0`), cards above, slicers in one row. Keep charts single-series and avoid dual axes.
- Don't commit `model/` (generated) or `.env`.
