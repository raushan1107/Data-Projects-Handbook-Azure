-- schema.sql - BrightPath's operational tables for the Success Hub, in the brightpath database (Azure SQL).
-- They live in their own schema, "hub", next to M3's tables. Fabric mirrors this schema.
-- Mirroring likes simple tables: a primary key on each, and no computed columns.
-- Safe to run again: it rebuilds the hub schema only, which also deletes logged interventions.

DROP PROCEDURE IF EXISTS hub.usp_log_intervention;
DROP TABLE IF EXISTS hub.interventions;
DROP TABLE IF EXISTS hub.assessments;
DROP TABLE IF EXISTS hub.sessions;
DROP TABLE IF EXISTS hub.students;
DROP TABLE IF EXISTS hub.batches;
DROP TABLE IF EXISTS hub.mentors;
GO
IF SCHEMA_ID('hub') IS NULL EXEC ('CREATE SCHEMA hub');
GO

CREATE TABLE hub.mentors (
    mentor_id   INT           NOT NULL CONSTRAINT pk_hub_mentors PRIMARY KEY,
    full_name   NVARCHAR(100) NOT NULL,
    email       NVARCHAR(200) NOT NULL CONSTRAINT uq_hub_mentors_email UNIQUE
);
CREATE TABLE hub.batches (
    batch_code  VARCHAR(20)   NOT NULL CONSTRAINT pk_hub_batches PRIMARY KEY,
    course_name NVARCHAR(100) NOT NULL,
    room        NVARCHAR(20)  NOT NULL,
    starts_at   VARCHAR(5)    NOT NULL
);
CREATE TABLE hub.students (
    student_id      VARCHAR(10)   NOT NULL CONSTRAINT pk_hub_students PRIMARY KEY,
    full_name       NVARCHAR(100) NOT NULL,
    email           NVARCHAR(200) NOT NULL,
    phone           VARCHAR(15)   NOT NULL,
    batch_code      VARCHAR(20)   NOT NULL CONSTRAINT fk_hub_students_batch  REFERENCES hub.batches (batch_code),
    mentor_id       INT           NOT NULL CONSTRAINT fk_hub_students_mentor REFERENCES hub.mentors (mentor_id),
    fee_overdue_inr INT           NOT NULL CONSTRAINT ck_hub_students_fee CHECK (fee_overdue_inr >= 0)
);
CREATE TABLE hub.sessions (                       -- every lesson that takes place: needed to notice who is NOT there
    session_id   VARCHAR(30) NOT NULL CONSTRAINT pk_hub_sessions PRIMARY KEY,
    batch_code   VARCHAR(20) NOT NULL CONSTRAINT fk_hub_sessions_batch REFERENCES hub.batches (batch_code),
    session_date DATE        NOT NULL
);
CREATE TABLE hub.assessments (
    assessment_id INT          NOT NULL CONSTRAINT pk_hub_assessments PRIMARY KEY,
    student_id    VARCHAR(10)  NOT NULL CONSTRAINT fk_hub_assessments_student REFERENCES hub.students (student_id),
    assessment    NVARCHAR(50) NOT NULL,
    score         INT          NOT NULL,
    max_score     INT          NOT NULL,
    taken_on      DATE         NOT NULL,
    CONSTRAINT ck_hub_assessments_score CHECK (score BETWEEN 0 AND max_score)
);
CREATE TABLE hub.interventions (                  -- what mentors did about it: written by mentor_app.py
    intervention_id INT IDENTITY(1,1) NOT NULL CONSTRAINT pk_hub_interventions PRIMARY KEY,
    student_id      VARCHAR(10)   NOT NULL CONSTRAINT fk_hub_interventions_student REFERENCES hub.students (student_id),
    mentor_id       INT           NOT NULL CONSTRAINT fk_hub_interventions_mentor  REFERENCES hub.mentors (mentor_id),
    action          VARCHAR(30)   NOT NULL CONSTRAINT ck_hub_interventions_action
                    CHECK (action IN ('Called', 'Met in person', 'Extra class booked', 'Fee plan agreed')),
    note            NVARCHAR(500) NOT NULL,
    logged_on       DATE          NOT NULL
);
GO

CREATE PROCEDURE hub.usp_log_intervention
    @student_id VARCHAR(10), @mentor_id INT, @action VARCHAR(30), @note NVARCHAR(500), @logged_on DATE
AS
BEGIN
    SET NOCOUNT ON;
    -- A mentor can only log work with their own students
    IF NOT EXISTS (SELECT 1 FROM hub.students WHERE student_id = @student_id AND mentor_id = @mentor_id)
        THROW 50001, 'That student is not assigned to this mentor.', 1;
    INSERT INTO hub.interventions (student_id, mentor_id, action, note, logged_on)
    VALUES (@student_id, @mentor_id, @action, @note, @logged_on);
END;
GO
