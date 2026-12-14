-- queries.sql - M2's questions, now in T-SQL, plus two that only Azure SQL can answer.
-- Each query starts with a "-- name:" line. The app lists them and runs them
-- as demo_reader, a user who may read but never change anything.

-- name: Q1 · All courses, cheapest first
SELECT course_code, course_name, duration_weeks, fee_inr
FROM dbo.courses
ORDER BY fee_inr;

-- name: Q2 · The three most expensive courses (TOP: T-SQL's version of LIMIT)
SELECT TOP (3) course_name, fee_inr
FROM dbo.courses
ORDER BY fee_inr DESC;

-- name: Q3 · Who is in which batch, with their trainer (JOIN four tables)
SELECT s.full_name AS student, c.course_name, b.batch_code, b.start_date, t.full_name AS trainer
FROM dbo.enrolments e
JOIN dbo.students s ON s.student_id  = e.student_id
JOIN dbo.batches  b ON b.batch_code  = e.batch_code
JOIN dbo.courses  c ON c.course_code = b.course_code
JOIN dbo.trainers t ON t.trainer_id  = b.trainer_id
ORDER BY b.start_date, s.full_name;

-- name: Q4 · Enrolments and revenue collected per course (GROUP BY)
SELECT c.course_name,
       COUNT(e.enrolment_id)  AS enrolments,
       SUM(e.amount_paid_inr) AS collected_inr
FROM dbo.courses c
JOIN dbo.batches    b ON b.course_code = c.course_code
JOIN dbo.enrolments e ON e.batch_code  = b.batch_code
GROUP BY c.course_name
ORDER BY collected_inr DESC;

-- name: Q5 · Batches and how full they are (a view)
SELECT *
FROM dbo.v_batch_fill
ORDER BY start_date;

-- name: Q6 · Fees still due (a view)
SELECT *
FROM dbo.v_fee_due
ORDER BY due_inr DESC;

-- name: Q7 · Days until each batch starts (real DATE arithmetic)
SELECT batch_code, start_date,
       DATEDIFF(DAY, CAST(SYSDATETIME() AS DATE), start_date) AS days_to_start
FROM dbo.batches
ORDER BY start_date;

-- name: Q8 · Money collected per month (FORMAT a date)
SELECT FORMAT(enrolled_on, 'yyyy-MM') AS month,
       COUNT(*)                       AS enrolments,
       SUM(amount_paid_inr)           AS collected_inr
FROM dbo.enrolments
GROUP BY FORMAT(enrolled_on, 'yyyy-MM')
ORDER BY month;

-- name: Q9 · Every table and how many rows it has (the system catalogue)
SELECT t.name AS table_name, SUM(p.rows) AS row_count
FROM sys.tables t
JOIN sys.partitions p ON p.object_id = t.object_id AND p.index_id IN (0, 1)
GROUP BY t.name
ORDER BY t.name;

-- name: Q10 · Which database am I connected to, and which tier is it?
SELECT DB_NAME()                                              AS database_name,
       CAST(DATABASEPROPERTYEX(DB_NAME(), 'Edition') AS NVARCHAR(60))          AS edition,
       CAST(DATABASEPROPERTYEX(DB_NAME(), 'ServiceObjective') AS NVARCHAR(60)) AS service_objective,
       USER_NAME()                                            AS running_as;
