-- 03_checks.sql - compare with expected.py after EXEC dbo.usp_refresh_risk '2027-03-12' (and again after '2027-03-15').

-- name: C1 · Things that must never happen (every row must be 0)
SELECT 'students missing from student_risk' AS test,
       (SELECT COUNT(*) FROM hub_mirror.hub.students) - (SELECT COUNT(*) FROM dbo.student_risk) AS problems
UNION ALL
SELECT 'students listed twice', COUNT(*) FROM (SELECT student_id FROM dbo.student_risk GROUP BY student_id HAVING COUNT(*) > 1) AS d
UNION ALL
SELECT 'at risk with no reason given', COUNT(*) FROM dbo.student_risk WHERE risk_points > 0 AND reasons = ''
UNION ALL
SELECT 'attendance outside 0 to 100', COUNT(*) FROM dbo.student_risk WHERE attendance_4w_pct NOT BETWEEN 0 AND 100;

-- name: C2 · Students per risk level
SELECT risk_level, COUNT(*) AS students FROM dbo.student_risk GROUP BY risk_level ORDER BY MAX(risk_points) DESC;

-- name: C3 · Each mentor's list
SELECT m.mentor_name, COUNT(*) AS students, SUM(CASE WHEN r.risk_level = 'High' THEN 1 ELSE 0 END) AS high,
       SUM(CASE WHEN r.risk_level = 'Medium' THEN 1 ELSE 0 END) AS medium
FROM dbo.student_risk AS r JOIN dbo.dim_mentor AS m ON m.mentor_id = r.mentor_id
GROUP BY m.mentor_id, m.mentor_name ORDER BY m.mentor_id;

-- name: C4 · The early warning: students whose attendance dropped by 20 points or more against their own earlier weeks
SELECT student_id, full_name, attendance_before_pct, attendance_2w_pct, avg_score_pct, risk_level
FROM dbo.student_risk WHERE reasons LIKE '%dropping%' ORDER BY attendance_2w_pct, student_id;
