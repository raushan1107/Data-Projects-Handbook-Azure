-- security.sql - who sees which rows, and which columns they see unmasked.
--   placement_team : every row, every column unmasked, can change data
--   recruiter      : only applications for THEIR companies, and only those candidates;
--                    name, email and phone unmasked (they must call people); PAN, birth date and CTC masked
--   analyst        : every row, every personal column masked; counts and trends only
-- Safe to run again.

-- 1. Roles and their permissions (the same idea as M3)
IF DATABASE_PRINCIPAL_ID('placement_team') IS NULL CREATE ROLE placement_team;
IF DATABASE_PRINCIPAL_ID('recruiter') IS NULL      CREATE ROLE recruiter;
IF DATABASE_PRINCIPAL_ID('analyst') IS NULL        CREATE ROLE analyst;
GO

GRANT SELECT, INSERT, UPDATE, DELETE ON SCHEMA::dbo TO placement_team;
GRANT UNMASK TO placement_team;                                      -- the whole database, unmasked

GRANT SELECT ON SCHEMA::dbo TO recruiter;
GRANT INSERT, UPDATE ON OBJECT::dbo.applications TO recruiter;       -- they log and move applications
GRANT UNMASK ON dbo.candidates(full_name) TO recruiter;              -- column by column: just what the job needs
GRANT UNMASK ON dbo.candidates(email) TO recruiter;
GRANT UNMASK ON dbo.candidates(phone) TO recruiter;

GRANT SELECT ON SCHEMA::dbo TO analyst;                              -- no UNMASK at all
GO

-- 2. Demo users WITHOUT LOGIN (nobody can sign in as them; the app borrows them with EXECUTE AS)
IF DATABASE_PRINCIPAL_ID('pt_priya') IS NULL   CREATE USER pt_priya WITHOUT LOGIN;
IF DATABASE_PRINCIPAL_ID('rec_ananya') IS NULL CREATE USER rec_ananya WITHOUT LOGIN;
IF DATABASE_PRINCIPAL_ID('rec_vikram') IS NULL CREATE USER rec_vikram WITHOUT LOGIN;
IF DATABASE_PRINCIPAL_ID('an_rahul') IS NULL   CREATE USER an_rahul WITHOUT LOGIN;
GO
IF IS_ROLEMEMBER('placement_team', 'pt_priya') = 0 ALTER ROLE placement_team ADD MEMBER pt_priya;
IF IS_ROLEMEMBER('recruiter', 'rec_ananya') = 0     ALTER ROLE recruiter ADD MEMBER rec_ananya;
IF IS_ROLEMEMBER('recruiter', 'rec_vikram') = 0     ALTER ROLE recruiter ADD MEMBER rec_vikram;
IF IS_ROLEMEMBER('analyst', 'an_rahul') = 0         ALTER ROLE analyst ADD MEMBER an_rahul;
GO

-- 3. Row-level security: predicate functions say "may the current user see this row?"
--    They return one row (allowed) or no rows (hidden). SCHEMABINDING stops anyone
--    dropping or changing the tables underneath them while the policy is on.
DROP SECURITY POLICY IF EXISTS sec.careers_policy;
GO
CREATE OR ALTER FUNCTION sec.fn_company_access(@company_id INT)
RETURNS TABLE
WITH SCHEMABINDING
AS
RETURN
    SELECT 1 AS allowed
    WHERE IS_ROLEMEMBER('placement_team') = 1
       OR IS_ROLEMEMBER('analyst') = 1
       OR IS_ROLEMEMBER('db_owner') = 1                     -- you, the admin, still see everything
       OR EXISTS (SELECT 1 FROM sec.recruiter_companies AS rc
                  WHERE rc.company_id = @company_id AND rc.user_name = USER_NAME());
GO

CREATE OR ALTER FUNCTION sec.fn_candidate_access(@candidate_id CHAR(4))
RETURNS TABLE
WITH SCHEMABINDING
AS
RETURN
    SELECT 1 AS allowed
    WHERE IS_ROLEMEMBER('placement_team') = 1
       OR IS_ROLEMEMBER('analyst') = 1
       OR IS_ROLEMEMBER('db_owner') = 1
       OR EXISTS (SELECT 1 FROM dbo.applications AS a
                  JOIN sec.recruiter_companies AS rc ON rc.company_id = a.company_id
                  WHERE a.candidate_id = @candidate_id AND rc.user_name = USER_NAME());
GO

-- 4. The policy ties the functions to the tables.
--    FILTER hides rows from SELECT, UPDATE and DELETE (quietly: 0 rows affected).
--    BLOCK refuses writes that would create or move a row outside what you may see (loudly: an error).
CREATE SECURITY POLICY sec.careers_policy
    ADD FILTER PREDICATE sec.fn_company_access(company_id)     ON dbo.applications,
    ADD BLOCK  PREDICATE sec.fn_company_access(company_id)     ON dbo.applications AFTER INSERT,
    ADD BLOCK  PREDICATE sec.fn_company_access(company_id)     ON dbo.applications AFTER UPDATE,
    ADD FILTER PREDICATE sec.fn_candidate_access(candidate_id) ON dbo.candidates
WITH (STATE = ON);
GO
