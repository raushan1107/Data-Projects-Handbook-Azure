-- seed.sql - facts that are NOT in the spreadsheet (DML: Data Manipulation Language)
-- Run after the spreadsheet has been loaded, because it looks up existing rows.

-- A new course with no batch yet. Only possible now that courses have their own
-- table: in the flat spreadsheet a course could only exist if someone enrolled.
INSERT INTO courses (course_code, course_name, duration_weeks, fee_inr)
VALUES ('PBI-210', 'Power BI Deep Dive', 3, 6500);

-- A planned batch with no students yet. INSERT ... SELECT finds the trainer's id
-- by name, so we never type a number that might be wrong.
INSERT INTO batches (batch_code, course_code, trainer_id, start_date, mode)
SELECT 'DA-201-MAR', 'DA-201', trainer_id, '2027-03-02', 'Classroom'
FROM trainers
WHERE full_name = 'Arjun Malhotra';
