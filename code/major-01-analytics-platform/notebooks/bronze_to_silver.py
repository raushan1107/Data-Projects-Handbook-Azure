# bronze_to_silver.py - ShopNest's lakehouse: bronze (as received) -> silver (clean, one row per thing).
#
# How to use it: open the lakehouse shopnest_lakehouse, choose Open notebook -> New notebook, name it
# nb_bronze_to_silver, then paste each CELL below into its own notebook cell and run them in order.
# `spark` and `display` already exist in a Fabric notebook. The rules match expected.py line for line.

# ---------------------------------------------------------------- CELL 1: settings
from datetime import date, timedelta

from pyspark.sql import functions as F
from pyspark.sql.window import Window

BRONZE = "Files/shopnest"                   # the shortcut to lake/bronze/shopnest/platform
FIRST_DAY, LAST_DAY = date(2027, 1, 1), date(2027, 3, 31)


def save(df, name):
    """Write a Delta table in the lakehouse, replacing the last version."""
    df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(name)


# ---------------------------------------------------------------- CELL 2: read bronze
orders_raw = spark.read.option("header", True).csv(f"{BRONZE}/orders/")          # 90 files, one table
customers_raw = spark.read.option("header", True).csv(f"{BRONZE}/crm/")
returns_raw = spark.read.json(f"{BRONZE}/returns/")                              # nested JSON
products = spark.read.table("bronze_ref_products")                               # copied from Azure SQL
cities = spark.read.table("bronze_ref_cities")
print("bronze rows:", orders_raw.count(), customers_raw.count(), returns_raw.count())

# ---------------------------------------------------------------- CELL 3: silver customers (every monthly snapshot)
customers = (customers_raw
    .withColumn("full_name", F.trim("full_name"))
    .withColumn("email", F.lower(F.trim("email")))
    .withColumn("city", F.trim("city"))
    .withColumn("tier", F.initcap(F.trim("tier")))                               # "GOLD" -> "Gold"
    .withColumn("snapshot_date", F.to_date("snapshot_date"))
    .dropDuplicates(["customer_id", "snapshot_date"]))
save(customers, "silver_customers")                                              # names and emails stop here
print("silver_customers:", customers.count())

# ---------------------------------------------------------------- CELL 4: orders - tidy, then keep the latest version
city = F.trim("city")
tidy = (orders_raw
    .withColumn("city", F.when(city == "Bangalore", "Bengaluru").when(city == "Bombay", "Mumbai")
                         .when(city == "Gurgaon", "Gurugram").otherwise(city))
    .withColumn("status", F.initcap(F.trim("status")))
    .withColumn("order_date", F.to_date("order_date"))
    .withColumn("exported_on", F.to_date("exported_on"))
    .withColumn("quantity", F.col("quantity").cast("int"))
    .withColumn("unit_price_inr", F.regexp_replace("unit_price_inr", ",", "").cast("int")))   # "1,149" -> 1149

latest_first = Window.partitionBy("order_id").orderBy(F.col("exported_on").desc())
latest = tidy.withColumn("rn", F.row_number().over(latest_first)).filter("rn = 1").drop("rn")
print("latest version of each order:", latest.count(), "- replaced or repeated:", tidy.count() - latest.count())

# ---------------------------------------------------------------- CELL 5: orders - check, then split good from bad
known_products = products.select("product_id", F.lit(True).alias("product_ok"))
known_customers = customers.select("customer_id").distinct().withColumn("customer_ok", F.lit(True))
known_cities = cities.select("city", F.lit(True).alias("city_ok"))

checked = (latest
    .join(known_products, "product_id", "left").join(known_customers, "customer_id", "left")
    .join(known_cities, "city", "left")
    .withColumn("reason", F.when(F.col("product_ok").isNull(), "unknown product")       # the first broken rule
                           .when(F.col("customer_ok").isNull(), "unknown customer")
                           .when(F.col("city_ok").isNull(), "unknown city")
                           .when(F.col("quantity").isNull() | (F.col("quantity") <= 0), "bad quantity")
                           .when(F.col("unit_price_inr").isNull() | (F.col("unit_price_inr") <= 0), "bad price")
                           .when(~F.col("status").isin("Delivered", "Cancelled"), "unknown status"))
    .drop("product_ok", "customer_ok", "city_ok"))

good = checked.filter("reason IS NULL").drop("reason")
bad = checked.filter("reason IS NOT NULL")
save(good, "silver_orders")
save(bad, "silver_orders_quarantine")                                            # kept, with the reason
print("silver_orders:", good.count(), "- quarantined:", bad.count())
display(bad.groupBy("reason").agg(F.count("*").alias("orders")).orderBy("reason"))

# ---------------------------------------------------------------- CELL 6: silver returns
returns = (returns_raw
    .select("return_id", "order_id", F.to_date("returned_on").alias("returned_on"), "reason",
            F.col("refund.amount_inr").cast("int").alias("refund_inr"),          # flatten the nested object
            F.col("refund.method").alias("refund_method"))
    .dropDuplicates(["return_id"])                                               # some were sent twice
    .join(good.select("order_id"), "order_id", "left_semi"))                     # only for orders we trust
save(returns, "silver_returns")
print("silver_returns:", returns.count())

# ---------------------------------------------------------------- CELL 7: a calendar, one row per day
days = [FIRST_DAY + timedelta(days=n) for n in range((LAST_DAY - FIRST_DAY).days + 1)]
calendar = spark.createDataFrame(
    [(int(f"{d:%Y%m%d}"), d, d.year, d.month, f"{d:%b}", f"{d:%Y-%m}", f"{d:%a}", d.weekday() >= 5) for d in days],
    ["date_key", "date", "year", "month_number", "month_name", "year_month", "weekday", "is_weekend"])
save(calendar, "silver_calendar")
print("silver_calendar:", calendar.count())
