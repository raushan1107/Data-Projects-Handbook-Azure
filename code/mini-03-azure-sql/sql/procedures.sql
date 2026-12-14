-- procedures.sql - a stored procedure: code that lives and runs INSIDE the database
-- SQLite has no stored procedures, which is one reason we moved to Azure SQL.
--
-- Why put this logic in the database instead of in Python?
--   * Every app (website, admissions desk, a script) enrols students the same way.
--   * Staff can be allowed to RUN the procedure without touching the tables (security.sql).
--   * One round trip to the database instead of several.

CREATE OR ALTER PROCEDURE dbo.usp_enrol_student
    @email       NVARCHAR(254),
    @batch_code  VARCHAR(20),
    @amount_inr  INT
AS
BEGIN
    SET NOCOUNT ON;      -- don't send "1 row affected" messages back
    SET XACT_ABORT ON;   -- any error cancels the whole transaction

    DECLARE @student_id INT =
        (SELECT student_id FROM dbo.students WHERE email = LOWER(TRIM(@email)));

    IF @student_id IS NULL
        THROW 50001, 'No student with that email address.', 1;

    BEGIN TRY
        BEGIN TRANSACTION;

        -- Step 1: the enrolment
        INSERT INTO dbo.enrolments (student_id, batch_code, enrolled_on, amount_paid_inr, status)
        VALUES (@student_id, @batch_code, CAST(SYSDATETIME() AS DATE), 0, 'Active');

        -- Step 2: the payment. A negative amount breaks ck_enrolments_paid here,
        -- AFTER step 1 succeeded, and the CATCH block undoes step 1 too.
        UPDATE dbo.enrolments
        SET amount_paid_inr = @amount_inr
        WHERE student_id = @student_id AND batch_code = @batch_code;

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        THROW;   -- re-raise the original error so the caller sees what went wrong
    END CATCH;

    -- Return the new row so the caller can show it
    SELECT e.enrolment_id, s.full_name, e.batch_code, e.enrolled_on, e.amount_paid_inr
    FROM dbo.enrolments e
    JOIN dbo.students s ON s.student_id = e.student_id
    WHERE e.student_id = @student_id AND e.batch_code = @batch_code;
END;
GO
