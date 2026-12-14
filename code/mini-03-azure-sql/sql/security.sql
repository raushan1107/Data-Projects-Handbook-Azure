-- security.sql - who may do what (DCL: Data Control Language)
-- Least privilege: give each kind of user exactly what their job needs.
-- Safe to run again: every statement checks before it creates.

-- Roles are groups of permissions. Grant to the role, then add people to the role.
IF DATABASE_PRINCIPAL_ID('report_reader') IS NULL
    CREATE ROLE report_reader;
IF DATABASE_PRINCIPAL_ID('enrolment_clerk') IS NULL
    CREATE ROLE enrolment_clerk;
GO

-- Report readers may read every table and view in the dbo schema, and change nothing.
GRANT SELECT ON SCHEMA::dbo TO report_reader;

-- Clerks may enrol students ONLY through the stored procedure. They have no
-- direct rights on the tables at all. The procedure can still write to them,
-- because the procedure and the tables have the same owner (ownership chaining).
GRANT EXECUTE ON OBJECT::dbo.usp_enrol_student TO enrolment_clerk;
GO

-- Two demo users WITHOUT LOGIN: nobody can sign in as them. The app borrows
-- their permissions with EXECUTE AS, so you can see each role in action
-- without creating real accounts.
IF DATABASE_PRINCIPAL_ID('demo_reader') IS NULL
    CREATE USER demo_reader WITHOUT LOGIN;
IF DATABASE_PRINCIPAL_ID('demo_clerk') IS NULL
    CREATE USER demo_clerk WITHOUT LOGIN;
GO

IF IS_ROLEMEMBER('report_reader', 'demo_reader') = 0
    ALTER ROLE report_reader ADD MEMBER demo_reader;
IF IS_ROLEMEMBER('enrolment_clerk', 'demo_clerk') = 0
    ALTER ROLE enrolment_clerk ADD MEMBER demo_clerk;
GO

-- For a REAL colleague with a Microsoft Entra account, it would be:
--   CREATE USER [neha@brightpath.example] FROM EXTERNAL PROVIDER;
--   ALTER ROLE report_reader ADD MEMBER [neha@brightpath.example];
-- (Step 12 on the project page shows how, if you have a second account to try it with.)
