# Relationships in sm_shopnest

All are one-to-many, single direction (the dimension filters the fact).

| One side | Many side | Column |
|---|---|---|
| `dim_date` | `fact_sales` | `date_key` |
| `dim_date` | `fact_target` | `date_key` |
| `dim_product` | `fact_sales` | `product_key` |
| `dim_customer` | `fact_sales` | `customer_key` |
| `dim_city` | `fact_sales` | `city_key` |
| `dim_region` | `dim_city` | `region` |
| `dim_region` | `fact_target` | `region` |

`sec_region_manager` has **no** relationship. The role's DAX looks it up. Hide it from report view.
Mark `dim_date` as the date table (column `date`), and sort `month_name` by `month_number`.
