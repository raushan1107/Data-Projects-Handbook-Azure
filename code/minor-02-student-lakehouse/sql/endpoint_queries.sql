-- endpoint_queries.sql - T-SQL on the lakehouse's SQL analytics endpoint.
-- Open it from the lakehouse (switch "Lakehouse" to "SQL analytics endpoint" at the top right),
-- then New SQL query. The endpoint reads the same Delta tables Spark wrote: no copy, no load.
-- It is READ-ONLY for data: SELECT, views, functions and procedures yes; INSERT/UPDATE/DELETE no.

-- name: Q1 · Attendance by course and month (the gold table)
SELECT course_code, course_name, month, sessions, attendance_pct
FROM dbo.gold_attendance_monthly
ORDER BY course_code, month;

-- name: Q2 · Who needs a call this week? At-risk students, worst first
SELECT TOP (20) student_id, full_name, city, course_code, attendance_pct, avg_score_pct,
       missing_submissions, risk_reason
FROM dbo.gold_student_progress
WHERE at_risk = 1
ORDER BY attendance_pct ASC, avg_score_pct ASC;

-- name: Q3 · At-risk students per course (compare with expected.py)
SELECT course_code, COUNT(*) AS students, SUM(CAST(at_risk AS INT)) AS at_risk
FROM dbo.gold_student_progress
GROUP BY course_code
ORDER BY course_code;

-- name: Q4 · Silver is queryable too: average score by assessment and grader
SELECT assessment, grader_name, COUNT(*) AS submissions, ROUND(AVG(score_pct), 1) AS avg_score_pct
FROM dbo.silver_assessments
WHERE submitted = 1
GROUP BY assessment, grader_name
ORDER BY assessment, grader_name;

-- name: Q5 · A view for the counsellors (views ARE allowed on the endpoint)
CREATE OR ALTER VIEW dbo.v_counsellor_list AS
SELECT s.student_id, s.full_name, s.city, c.course_name, s.attendance_pct, s.avg_score_pct, s.risk_reason
FROM dbo.gold_student_progress AS s
JOIN dbo.silver_courses AS c ON c.course_code = s.course_code
WHERE s.at_risk = 1;

-- name: Q6 · Try to change data here (it fails: the endpoint is read-only)
UPDATE dbo.gold_student_progress SET at_risk = 0 WHERE student_id = 'S0001';
