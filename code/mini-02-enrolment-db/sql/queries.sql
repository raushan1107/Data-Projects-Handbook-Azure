-- queries.sql - the questions BrightPath's admissions team asks (DQL: Data Query Language)
-- Each query starts with a "-- name:" line. db.py reads these, and the app lists them.

-- name: Q1 · All courses, cheapest first
SELECT course_code, course_name, duration_weeks, fee_inr
FROM courses
ORDER BY fee_inr;

-- name: Q2 · Students who live in Noida
SELECT full_name, email
FROM students
WHERE city = 'Noida'
ORDER BY full_name;

-- name: Q3 · Who is in which batch, with their trainer (JOIN four tables)
SELECT s.full_name AS student, c.course_name, b.batch_code, b.start_date, t.full_name AS trainer
FROM enrolments e
JOIN students s ON s.student_id  = e.student_id
JOIN batches  b ON b.batch_code  = e.batch_code
JOIN courses  c ON c.course_code = b.course_code
JOIN trainers t ON t.trainer_id  = b.trainer_id
ORDER BY b.start_date, s.full_name;

-- name: Q4 · Enrolments and revenue collected per course (GROUP BY)
SELECT c.course_name,
       COUNT(e.enrolment_id)  AS enrolments,
       SUM(e.amount_paid_inr) AS collected_inr
FROM courses c
JOIN batches    b ON b.course_code = c.course_code
JOIN enrolments e ON e.batch_code  = b.batch_code
GROUP BY c.course_name
ORDER BY collected_inr DESC;

-- name: Q5 · Courses with more than 5 enrolments (HAVING filters groups)
SELECT c.course_name, COUNT(*) AS enrolments
FROM courses c
JOIN batches    b ON b.course_code = c.course_code
JOIN enrolments e ON e.batch_code  = b.batch_code
GROUP BY c.course_name
HAVING COUNT(*) > 5
ORDER BY enrolments DESC;

-- name: Q6 · Batches and how full they are, including empty ones (a view with LEFT JOIN)
SELECT *
FROM v_batch_fill
ORDER BY start_date;

-- name: Q7 · Fees still due (a view)
SELECT *
FROM v_fee_due
ORDER BY due_inr DESC;

-- name: Q8 · Courses nobody has a batch for yet (LEFT JOIN + IS NULL)
SELECT c.course_code, c.course_name
FROM courses c
LEFT JOIN batches b ON b.course_code = c.course_code
WHERE b.batch_code IS NULL;

-- name: Q9 · Students in more than one course (subquery)
SELECT full_name, email
FROM students
WHERE student_id IN (
    SELECT student_id FROM enrolments GROUP BY student_id HAVING COUNT(*) > 1
)
ORDER BY full_name;
