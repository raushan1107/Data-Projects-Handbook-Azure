-- 01_schema.sql - the analytical tables of the Success Hub, in the Fabric Warehouse hub_wh.

DROP TABLE IF EXISTS dbo.student_risk;
DROP TABLE IF EXISTS dbo.student_risk_history;
DROP TABLE IF EXISTS dbo.dim_mentor;

CREATE TABLE dbo.dim_mentor (mentor_id INT NOT NULL, mentor_name VARCHAR(100) NOT NULL, mentor_email VARCHAR(200) NOT NULL);

-- One row per student: where they stand today, and WHY
CREATE TABLE dbo.student_risk (
    student_id VARCHAR(10) NOT NULL, full_name VARCHAR(100) NOT NULL, batch_code VARCHAR(20) NOT NULL,
    course_name VARCHAR(100) NOT NULL, mentor_id INT NOT NULL, as_of DATE NOT NULL,
    attendance_4w_pct DECIMAL(5,1) NOT NULL,          -- the last 28 days
    attendance_before_pct DECIMAL(5,1) NOT NULL,      -- everything before the last 14 days
    attendance_2w_pct DECIMAL(5,1) NOT NULL,          -- the last 14 days
    avg_score_pct DECIMAL(5,1) NOT NULL,
    fee_overdue_inr INT NOT NULL,
    risk_points INT NOT NULL, risk_level VARCHAR(10) NOT NULL, reasons VARCHAR(200) NOT NULL,
    last_contact_on DATE NULL, last_action VARCHAR(30) NULL
);

-- The same facts kept for every day the procedure ran, so the report can show a trend
CREATE TABLE dbo.student_risk_history (
    as_of DATE NOT NULL, student_id VARCHAR(10) NOT NULL, mentor_id INT NOT NULL, risk_points INT NOT NULL, risk_level VARCHAR(10) NOT NULL
);

ALTER TABLE dbo.dim_mentor   ADD CONSTRAINT pk_dim_mentor   PRIMARY KEY NONCLUSTERED (mentor_id)  NOT ENFORCED;
ALTER TABLE dbo.student_risk ADD CONSTRAINT pk_student_risk PRIMARY KEY NONCLUSTERED (student_id) NOT ENFORCED;
