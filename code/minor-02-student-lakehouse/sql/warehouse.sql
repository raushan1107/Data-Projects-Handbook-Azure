-- warehouse.sql - the same workspace, a Fabric WAREHOUSE (brightpath_wh): full T-SQL, including writes.
-- Run it in the warehouse's query editor. Three-part names (database.schema.table) read
-- the lakehouse directly: both live in OneLake, so nothing is copied until you ask for it.

-- name: W1 · A table the counsellors write to (DDL works here, unlike the endpoint)
DROP TABLE IF EXISTS dbo.intervention_plan;
CREATE TABLE dbo.intervention_plan (
    student_id     VARCHAR(10)  NOT NULL,
    course_code    VARCHAR(10)  NOT NULL,
    risk_reason    VARCHAR(40)  NOT NULL,
    action         VARCHAR(200) NOT NULL,
    owner          VARCHAR(50)  NOT NULL,
    due_on         DATE         NOT NULL,
    status         VARCHAR(20)  NOT NULL
);

-- name: W2 · Fill it from the lakehouse's gold table (a cross-database query)
INSERT INTO dbo.intervention_plan (student_id, course_code, risk_reason, action, owner, due_on, status)
SELECT student_id, course_code, risk_reason,
       CASE risk_reason
            WHEN 'attendance' THEN 'Call the student about missed classes'
            WHEN 'scores'     THEN 'Book a doubt-clearing session with the trainer'
            ELSE                   'Meet the student and the trainer together'
       END,
       'Counsellor', DATEADD(DAY, 7, CAST('2027-04-01' AS DATE)), 'Open'
FROM brightpath_lakehouse.dbo.gold_student_progress
WHERE at_risk = 1;

-- name: W3 · Updates work in a warehouse (the same UPDATE failed on the endpoint)
UPDATE dbo.intervention_plan SET status = 'Done' WHERE student_id = (SELECT MIN(student_id) FROM dbo.intervention_plan);
SELECT status, COUNT(*) AS plans FROM dbo.intervention_plan GROUP BY status;

-- name: W4 · CREATE TABLE AS SELECT (CTAS): a summary table in one statement
DROP TABLE IF EXISTS dbo.course_risk_summary;
CREATE TABLE dbo.course_risk_summary AS
SELECT p.course_code, m.course_name, COUNT(*) AS students_at_risk
FROM dbo.intervention_plan AS p
JOIN (SELECT DISTINCT course_code, course_name FROM brightpath_lakehouse.dbo.gold_attendance_monthly) AS m
  ON m.course_code = p.course_code
GROUP BY p.course_code, m.course_name;

SELECT * FROM dbo.course_risk_summary ORDER BY students_at_risk DESC;
