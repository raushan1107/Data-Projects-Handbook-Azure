-- schema.sql - BrightPath's enrolment database (DDL: Data Definition Language)
-- One fact in one place: each table describes ONE kind of thing.
-- Written for SQLite. M3 moves it to Azure SQL Database (T-SQL), and the
-- differences are small: that is the point of learning standard SQL.

PRAGMA foreign_keys = ON;   -- SQLite only enforces FOREIGN KEY rules when this is on

DROP VIEW IF EXISTS v_fee_due;
DROP VIEW IF EXISTS v_batch_fill;
DROP TABLE IF EXISTS enrolments;
DROP TABLE IF EXISTS batches;
DROP TABLE IF EXISTS trainers;
DROP TABLE IF EXISTS courses;
DROP TABLE IF EXISTS students;

-- A person who studies at BrightPath. Email is the natural key, so it must be unique.
CREATE TABLE students (
    student_id   INTEGER PRIMARY KEY,            -- surrogate key: a number the database assigns
    full_name    TEXT    NOT NULL,
    email        TEXT    NOT NULL UNIQUE,        -- no two students share an email
    city         TEXT
);

-- What BrightPath sells. The fee lives HERE, once, not on every enrolment row.
CREATE TABLE courses (
    course_code     TEXT    PRIMARY KEY,         -- natural key: BrightPath already uses these codes
    course_name     TEXT    NOT NULL,
    duration_weeks  INTEGER NOT NULL CHECK (duration_weeks > 0),
    fee_inr         INTEGER NOT NULL CHECK (fee_inr >= 0)
);

CREATE TABLE trainers (
    trainer_id   INTEGER PRIMARY KEY,
    full_name    TEXT    NOT NULL UNIQUE
);

-- One run of a course: a start date, a mode and a trainer.
CREATE TABLE batches (
    batch_code   TEXT    PRIMARY KEY,
    course_code  TEXT    NOT NULL REFERENCES courses (course_code),
    trainer_id   INTEGER NOT NULL REFERENCES trainers (trainer_id),
    start_date   TEXT    NOT NULL,               -- ISO 8601 text (YYYY-MM-DD); SQLite has no DATE type
    mode         TEXT    NOT NULL CHECK (mode IN ('Online', 'Classroom', 'Hybrid'))
);

-- The link between a student and a batch: a many-to-many relationship.
CREATE TABLE enrolments (
    enrolment_id     INTEGER PRIMARY KEY,
    student_id       INTEGER NOT NULL REFERENCES students (student_id),
    batch_code       TEXT    NOT NULL REFERENCES batches (batch_code),
    enrolled_on      TEXT    NOT NULL,
    amount_paid_inr  INTEGER NOT NULL DEFAULT 0 CHECK (amount_paid_inr >= 0),
    status           TEXT    NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Completed', 'Dropped')),
    UNIQUE (student_id, batch_code)              -- the same student can't join the same batch twice
);

-- Indexes: like the index at the back of a book. They make lookups by these
-- columns fast, at the cost of a little extra storage and slower writes.
CREATE INDEX ix_enrolments_batch ON enrolments (batch_code);
CREATE INDEX ix_batches_course   ON batches (course_code);

-- Views: saved queries that behave like read-only tables.
-- How full is each batch?
CREATE VIEW v_batch_fill AS
SELECT b.batch_code,
       c.course_name,
       b.start_date,
       b.mode,
       t.full_name            AS trainer,
       COUNT(e.enrolment_id)  AS students
FROM batches b
JOIN courses  c ON c.course_code = b.course_code
JOIN trainers t ON t.trainer_id  = b.trainer_id
LEFT JOIN enrolments e ON e.batch_code = b.batch_code AND e.status <> 'Dropped'
GROUP BY b.batch_code, c.course_name, b.start_date, b.mode, t.full_name;

-- Who still owes money? The fee comes from courses, so it is always the current one.
CREATE VIEW v_fee_due AS
SELECT s.full_name,
       s.email,
       e.batch_code,
       c.fee_inr,
       e.amount_paid_inr,
       c.fee_inr - e.amount_paid_inr AS due_inr
FROM enrolments e
JOIN students s ON s.student_id  = e.student_id
JOIN batches  b ON b.batch_code  = e.batch_code
JOIN courses  c ON c.course_code = b.course_code
WHERE e.status = 'Active'
  AND e.amount_paid_inr < c.fee_inr;
