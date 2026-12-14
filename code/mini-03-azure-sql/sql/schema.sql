-- schema.sql - BrightPath's enrolment database in T-SQL (Azure SQL Database)
-- The SAME design as M2's sql/schema.sql. Put the two files side by side:
-- the ideas are identical, only the dialect (the "accent" of SQL) changes.
--
-- "GO" is not SQL. It tells tools where one batch ends and the next begins,
-- because some statements (CREATE VIEW, CREATE PROCEDURE) must start a batch.
-- azure_sql.run_script() splits this file on GO lines, just as VS Code's
-- mssql extension and sqlcmd do.

DROP VIEW  IF EXISTS dbo.v_fee_due;
DROP VIEW  IF EXISTS dbo.v_batch_fill;
DROP TABLE IF EXISTS dbo.enrolments;
DROP TABLE IF EXISTS dbo.batches;
DROP TABLE IF EXISTS dbo.trainers;
DROP TABLE IF EXISTS dbo.courses;
DROP TABLE IF EXISTS dbo.students;
GO

-- IDENTITY(1,1) = the database numbers new rows 1, 2, 3...
-- (SQLite did this automatically for INTEGER PRIMARY KEY.)
-- NVARCHAR stores any language's characters; the number is the maximum length.
-- Every constraint gets a NAME, so error messages and later changes can refer to it.
CREATE TABLE dbo.students (
    student_id  INT           IDENTITY(1,1) NOT NULL CONSTRAINT pk_students PRIMARY KEY,
    full_name   NVARCHAR(100) NOT NULL,
    email       NVARCHAR(254) NOT NULL CONSTRAINT uq_students_email UNIQUE,
    city        NVARCHAR(60)  NULL
);

CREATE TABLE dbo.courses (
    course_code     VARCHAR(10)   NOT NULL CONSTRAINT pk_courses PRIMARY KEY,
    course_name     NVARCHAR(100) NOT NULL,
    duration_weeks  TINYINT       NOT NULL CONSTRAINT ck_courses_weeks CHECK (duration_weeks > 0),
    fee_inr         INT           NOT NULL CONSTRAINT ck_courses_fee   CHECK (fee_inr >= 0)
);

CREATE TABLE dbo.trainers (
    trainer_id  INT           IDENTITY(1,1) NOT NULL CONSTRAINT pk_trainers PRIMARY KEY,
    full_name   NVARCHAR(100) NOT NULL CONSTRAINT uq_trainers_name UNIQUE
);

-- DATE is a real date type here (SQLite stored dates as text).
CREATE TABLE dbo.batches (
    batch_code   VARCHAR(20) NOT NULL CONSTRAINT pk_batches PRIMARY KEY,
    course_code  VARCHAR(10) NOT NULL CONSTRAINT fk_batches_courses  REFERENCES dbo.courses (course_code),
    trainer_id   INT         NOT NULL CONSTRAINT fk_batches_trainers REFERENCES dbo.trainers (trainer_id),
    start_date   DATE        NOT NULL,
    mode         VARCHAR(10) NOT NULL CONSTRAINT ck_batches_mode CHECK (mode IN ('Online', 'Classroom', 'Hybrid'))
);

CREATE TABLE dbo.enrolments (
    enrolment_id     INT         IDENTITY(1,1) NOT NULL CONSTRAINT pk_enrolments PRIMARY KEY,
    student_id       INT         NOT NULL CONSTRAINT fk_enrolments_students REFERENCES dbo.students (student_id),
    batch_code       VARCHAR(20) NOT NULL CONSTRAINT fk_enrolments_batches  REFERENCES dbo.batches (batch_code),
    enrolled_on      DATE        NOT NULL,
    amount_paid_inr  INT         NOT NULL CONSTRAINT df_enrolments_paid   DEFAULT 0
                                          CONSTRAINT ck_enrolments_paid   CHECK (amount_paid_inr >= 0),
    status           VARCHAR(10) NOT NULL CONSTRAINT df_enrolments_status DEFAULT 'Active'
                                          CONSTRAINT ck_enrolments_status CHECK (status IN ('Active', 'Completed', 'Dropped')),
    CONSTRAINT uq_enrolments_student_batch UNIQUE (student_id, batch_code)
);

-- Unlike SQLite, Azure SQL always enforces foreign keys: no PRAGMA needed.
CREATE INDEX ix_enrolments_batch ON dbo.enrolments (batch_code);
CREATE INDEX ix_batches_course   ON dbo.batches (course_code);
GO

CREATE VIEW dbo.v_batch_fill AS
SELECT b.batch_code,
       c.course_name,
       b.start_date,
       b.mode,
       t.full_name            AS trainer,
       COUNT(e.enrolment_id)  AS students
FROM dbo.batches b
JOIN dbo.courses  c ON c.course_code = b.course_code
JOIN dbo.trainers t ON t.trainer_id  = b.trainer_id
LEFT JOIN dbo.enrolments e ON e.batch_code = b.batch_code AND e.status <> 'Dropped'
GROUP BY b.batch_code, c.course_name, b.start_date, b.mode, t.full_name;
GO

CREATE VIEW dbo.v_fee_due AS
SELECT s.full_name,
       s.email,
       e.batch_code,
       c.fee_inr,
       e.amount_paid_inr,
       c.fee_inr - e.amount_paid_inr AS due_inr
FROM dbo.enrolments e
JOIN dbo.students s ON s.student_id  = e.student_id
JOIN dbo.batches  b ON b.batch_code  = e.batch_code
JOIN dbo.courses  c ON c.course_code = b.course_code
WHERE e.status = 'Active'
  AND e.amount_paid_inr < c.fee_inr;
GO
