-- 02_refresh_risk.sql - join three worlds and score every student. Run it as often as you like.
--   hub_mirror     Azure SQL, mirrored:   students, mentors, lessons, scores, interventions
--   hub_lakehouse  a shortcut to the Eventhouse table: attendance (history and live)
--   hub_wh         this warehouse:        the answer
--
-- The points, agreed with the mentors. Anyone can check them by hand:
--   2  attendance below 75% over the last four weeks
--   2  attendance dropped by 20 points or more in the last two weeks   <- the early warning
--   2  average score below 50%
--   1  fees overdue
--   High = 4 or more · Medium = 2 or 3 · Watch = 1 · On track = 0
CREATE OR ALTER PROCEDURE dbo.usp_refresh_risk @as_of DATE
AS
BEGIN
    SET NOCOUNT ON;
    BEGIN TRY
        BEGIN TRANSACTION;

        DELETE FROM dbo.dim_mentor;
        INSERT INTO dbo.dim_mentor (mentor_id, mentor_name, mentor_email)
        SELECT mentor_id, full_name, LOWER(email) FROM hub_mirror.hub.mentors;

        DELETE FROM dbo.student_risk;

        WITH register AS (
            -- One row for every student and every lesson they SHOULD have attended.
            -- No tap for it? Then they were absent. Double taps count once, visitors' cards never join.
            SELECT s.student_id, l.session_date,
                   CASE WHEN EXISTS (SELECT 1 FROM hub_lakehouse.dbo.attendance AS a
                                     WHERE a.session_id = l.session_id AND a.student_id = s.student_id) THEN 1.0 ELSE 0.0 END AS present
            FROM hub_mirror.hub.students AS s
            JOIN hub_mirror.hub.sessions AS l ON l.batch_code = s.batch_code
            WHERE l.session_date <= @as_of
        ), attendance AS (
            SELECT student_id,
                   100 * AVG(CASE WHEN session_date >  DATEADD(DAY, -28, @as_of) THEN present END) AS last_4w,
                   100 * AVG(CASE WHEN session_date <= DATEADD(DAY, -14, @as_of) THEN present END) AS before_2w,
                   100 * AVG(CASE WHEN session_date >  DATEADD(DAY, -14, @as_of) THEN present END) AS last_2w
            FROM register
            GROUP BY student_id
        ), scores AS (
            SELECT student_id, AVG(100.0 * score / max_score) AS avg_score
            FROM hub_mirror.hub.assessments WHERE taken_on <= @as_of GROUP BY student_id
        ), contact AS (
            SELECT student_id, action, logged_on,
                   ROW_NUMBER() OVER (PARTITION BY student_id ORDER BY logged_on DESC, intervention_id DESC) AS rn
            FROM hub_mirror.hub.interventions
        ), flags AS (
            SELECT s.student_id, s.full_name, s.batch_code, b.course_name, s.mentor_id, s.fee_overdue_inr,
                   a.last_4w, a.before_2w, a.last_2w, g.avg_score, c.logged_on, c.action,
                   CASE WHEN a.last_4w < 75 THEN 2 ELSE 0 END                 AS low_attendance,
                   CASE WHEN a.before_2w - a.last_2w >= 20 THEN 2 ELSE 0 END  AS dropping,
                   CASE WHEN g.avg_score < 50 THEN 2 ELSE 0 END               AS low_scores,
                   CASE WHEN s.fee_overdue_inr > 0 THEN 1 ELSE 0 END          AS fees
            FROM hub_mirror.hub.students AS s
            JOIN hub_mirror.hub.batches AS b ON b.batch_code = s.batch_code
            JOIN attendance AS a ON a.student_id = s.student_id
            JOIN scores AS g ON g.student_id = s.student_id
            LEFT JOIN contact AS c ON c.student_id = s.student_id AND c.rn = 1
        ), points AS (
            SELECT *, low_attendance + dropping + low_scores + fees AS total FROM flags
        )
        INSERT INTO dbo.student_risk (student_id, full_name, batch_code, course_name, mentor_id, as_of, attendance_4w_pct,
                                      attendance_before_pct, attendance_2w_pct, avg_score_pct, fee_overdue_inr,
                                      risk_points, risk_level, reasons, last_contact_on, last_action)
        SELECT student_id, full_name, batch_code, course_name, mentor_id, @as_of, last_4w, before_2w, last_2w, avg_score,
               fee_overdue_inr, total,
               CASE WHEN total >= 4 THEN 'High' WHEN total >= 2 THEN 'Medium' WHEN total = 1 THEN 'Watch' ELSE 'On track' END,
               CONCAT_WS(', ', CASE WHEN low_attendance > 0 THEN 'low attendance' END, CASE WHEN dropping > 0 THEN 'attendance dropping' END,
                               CASE WHEN low_scores > 0 THEN 'low scores' END, CASE WHEN fees > 0 THEN 'fees overdue' END),
               logged_on, action
        FROM points;

        DELETE FROM dbo.student_risk_history WHERE as_of = @as_of;      -- so running twice in a day is safe
        INSERT INTO dbo.student_risk_history (as_of, student_id, mentor_id, risk_points, risk_level)
        SELECT as_of, student_id, mentor_id, risk_points, risk_level FROM dbo.student_risk;

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH
END;
