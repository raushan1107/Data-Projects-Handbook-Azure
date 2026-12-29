# bronze_to_gold.py - BrightPath's lakehouse: bronze (as received) -> silver (clean) -> gold (ready to report).
#
# How to use it: open the lakehouse brightpath_lakehouse, choose Open notebook -> New notebook (that
# attaches the lakehouse to it), then paste each CELL below into its own notebook cell and run them
# top to bottom. `spark` and `display` already exist in a Fabric notebook.
# The rules here are the same as expected.py, which tells you the numbers you should get.

# ---------------------------------------------------------------- CELL 1: settings and imports
from pyspark.sql import functions as F
from pyspark.sql.window import Window

BRONZE = "Files/bronze/brightpath"          # where you uploaded data/bronze/
AT_RISK_ATTENDANCE = 75.0                   # below this attendance %, a student is at risk...
AT_RISK_SCORE = 50.0                        # ...or below this average score %

# ---------------------------------------------------------------- CELL 2: read bronze, exactly as received
courses_raw = spark.read.option("header", True).csv(f"{BRONZE}/courses.csv")
students_raw = spark.read.option("header", True).csv(f"{BRONZE}/students.csv")
attendance_raw = spark.read.option("header", True).csv(f"{BRONZE}/attendance/")   # every file in the folder
assessments_raw = spark.read.json(f"{BRONZE}/assessments.jsonl")                  # one JSON document per line

print("bronze rows:", courses_raw.count(), students_raw.count(), attendance_raw.count(), assessments_raw.count())
assessments_raw.printSchema()      # note `grader`: a nested object (struct) inside each document

# ---------------------------------------------------------------- CELL 3: silver students
students = (students_raw
    .withColumn("city", F.initcap(F.trim("city")))               # "  pune " and "PUNE" -> "Pune"
    .withColumn("email", F.lower(F.trim("email")))
    .withColumn("joined_on", F.to_date("joined_on"))
    .dropDuplicates(["student_id"]))                              # the export sent 6 students twice

students.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable("silver_students")
courses_raw.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable("silver_courses")
print("silver_students:", students.count(), "rows (bronze had", students_raw.count(), ")")

# ---------------------------------------------------------------- CELL 4: silver attendance
flag = F.upper(F.trim("present"))
attendance_typed = (attendance_raw
    .withColumn("session_date", F.to_date("session_date"))
    .withColumn("present", F.when(flag.isin("Y", "YES", "1"), True)
                            .when(flag.isin("N", "NO", "0"), False)))       # anything else -> null

orphans = attendance_typed.join(students, "student_id", "left_anti")         # not on the register
attendance = attendance_typed.join(students.select("student_id"), "student_id", "left_semi")

attendance.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable("silver_attendance")
print("silver_attendance:", attendance.count(), "rows ·", orphans.count(), "rows for unknown students left out")

# ---------------------------------------------------------------- CELL 5: silver assessments
valid = (F.col("score").isNull()) | ((F.col("score") >= 0) & (F.col("score") <= F.col("max_score")))
latest_first = Window.partitionBy("student_id", "assessment").orderBy(F.col("submitted_on").desc())

assessments = (assessments_raw
    .filter(valid)                                                 # 4 typos like 200 out of 20 go
    .withColumn("rn", F.row_number().over(latest_first))
    .filter("rn = 1").drop("rn")                                   # a resubmission replaces the first try
    .select("student_id", "course_code", "assessment",
            F.col("score").cast("int").alias("score"), F.col("max_score").cast("int").alias("max_score"),
            F.to_date("submitted_on").alias("submitted_on"),
            F.col("grader.name").alias("grader_name"),             # flatten the nested object
            F.col("score").isNotNull().alias("submitted"),
            (F.coalesce(F.col("score"), F.lit(0)) * 100.0 / F.col("max_score")).alias("score_pct")))

assessments.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable("silver_assessments")
print("silver_assessments:", assessments.count(), "rows ·",
      assessments_raw.filter(~valid).count(), "impossible scores left out")

# ---------------------------------------------------------------- CELL 6: gold - attendance by course and month
gold_monthly = (attendance
    .withColumn("month", F.date_format("session_date", "yyyy-MM"))
    .groupBy("course_code", "month")
    .agg(F.countDistinct("session_date").alias("sessions"),
         F.round(F.avg(F.col("present").cast("int")) * 100, 1).alias("attendance_pct"))
    .join(courses_raw.select("course_code", "course_name"), "course_code")
    .orderBy("course_code", "month"))

gold_monthly.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable("gold_attendance_monthly")
display(gold_monthly)

# ---------------------------------------------------------------- CELL 7: gold - one row per student, with a risk flag
att = attendance.groupBy("student_id").agg((F.avg(F.col("present").cast("int")) * 100).alias("attendance_pct"))
scores = assessments.groupBy("student_id").agg(
    F.avg("score_pct").alias("avg_score_pct"),
    F.sum(F.when(~F.col("submitted"), 1).otherwise(0)).alias("missing_submissions"))

low_att = F.col("attendance_pct") < AT_RISK_ATTENDANCE
low_score = F.col("avg_score_pct") < AT_RISK_SCORE
gold_students = (students.select("student_id", "full_name", "city", "course_code")
    .join(att, "student_id", "left").join(scores, "student_id", "left")
    .withColumn("at_risk", low_att | low_score)
    .withColumn("risk_reason", F.when(low_att & low_score, "attendance and scores")
                                .when(low_att, "attendance").when(low_score, "scores"))
    .withColumn("attendance_pct", F.round("attendance_pct", 1))   # round AFTER deciding the flag
    .withColumn("avg_score_pct", F.round("avg_score_pct", 1)))

gold_students.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable("gold_student_progress")
display(gold_students.groupBy("course_code").agg(F.count("*").alias("students"),
                                                 F.sum(F.col("at_risk").cast("int")).alias("at_risk"))
                     .orderBy("course_code"))

# ---------------------------------------------------------------- CELL 8: Delta keeps history (time travel)
display(spark.sql("DESCRIBE HISTORY gold_student_progress"))
# Run cell 7 again, then this cell: a second version appears. Read an old version with:
# spark.read.option("versionAsOf", 0).table("gold_student_progress")
