-- schema.sql - RR Skillverse Careers: candidates, companies and applications.
-- The personal columns are MASKED in the table definition itself (dynamic data masking):
-- the data is stored as it is, but anyone without UNMASK sees a masked version.
-- Safe to run again: it drops everything first, which DELETES the data.

-- Drop in reverse order: the policy is bound to the functions, the functions to the tables
DROP SECURITY POLICY IF EXISTS sec.careers_policy;
DROP FUNCTION IF EXISTS sec.fn_company_access;
DROP FUNCTION IF EXISTS sec.fn_candidate_access;
DROP TABLE IF EXISTS dbo.applications;
DROP TABLE IF EXISTS dbo.candidates;
DROP TABLE IF EXISTS dbo.companies;
DROP TABLE IF EXISTS sec.recruiter_companies;
GO

IF SCHEMA_ID('sec') IS NULL EXEC('CREATE SCHEMA sec');   -- security objects live apart from the data
GO

CREATE TABLE dbo.companies (
    company_id  INT           NOT NULL CONSTRAINT pk_companies PRIMARY KEY,
    name        NVARCHAR(100) NOT NULL,
    city        NVARCHAR(60)  NOT NULL
);

CREATE TABLE dbo.candidates (
    candidate_id     CHAR(4)       NOT NULL CONSTRAINT pk_candidates PRIMARY KEY,
    full_name        NVARCHAR(100) MASKED WITH (FUNCTION = 'partial(1,"xxxxx",0)')    NOT NULL,  -- Aarav Mehta -> Axxxxx
    email            NVARCHAR(200) MASKED WITH (FUNCTION = 'email()')                 NOT NULL,  -- aXXX@XXXX.com
    phone            VARCHAR(15)   MASKED WITH (FUNCTION = 'partial(0,"XXXXXX",4)')   NOT NULL,  -- XXXXXX0101
    date_of_birth    DATE          MASKED WITH (FUNCTION = 'default()')               NOT NULL,  -- 1900-01-01
    city             NVARCHAR(60)  NOT NULL,                                                     -- not personal enough to mask
    pan_number       CHAR(10)      MASKED WITH (FUNCTION = 'partial(2,"XXXXXXX",1)')  NOT NULL,  -- QWXXXXXXXK
    current_ctc_lpa  DECIMAL(5,2)  MASKED WITH (FUNCTION = 'default()')               NOT NULL,  -- 0.00
    expected_ctc_lpa DECIMAL(5,2)  MASKED WITH (FUNCTION = 'default()')               NOT NULL,
    CONSTRAINT uq_candidates_email UNIQUE (email),
    CONSTRAINT ck_candidates_ctc CHECK (current_ctc_lpa >= 0 AND expected_ctc_lpa >= 0)
);

CREATE TABLE dbo.applications (
    application_id INT IDENTITY(1001, 1) NOT NULL CONSTRAINT pk_applications PRIMARY KEY,
    candidate_id   CHAR(4)       NOT NULL CONSTRAINT fk_applications_candidate REFERENCES dbo.candidates (candidate_id),
    company_id     INT           NOT NULL CONSTRAINT fk_applications_company REFERENCES dbo.companies (company_id),
    role_title     NVARCHAR(100) NOT NULL,
    applied_on     DATE          NOT NULL,
    stage          NVARCHAR(20)  NOT NULL CONSTRAINT ck_applications_stage
                   CHECK (stage IN ('Applied', 'Screening', 'Interview', 'Offer', 'Rejected', 'Joined'))
);

-- Which recruiter works for which company. Row-level security reads this table.
CREATE TABLE sec.recruiter_companies (
    user_name  SYSNAME NOT NULL,
    company_id INT     NOT NULL CONSTRAINT fk_recruiter_companies_company REFERENCES dbo.companies (company_id),
    CONSTRAINT pk_recruiter_companies PRIMARY KEY (user_name, company_id)
);
GO
