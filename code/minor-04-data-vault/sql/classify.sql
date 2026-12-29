-- classify.sql - label the sensitive columns (Data Discovery & Classification).
-- Labels travel with the column: the portal shows them, auditing records when they are read,
-- and governance tools can report on them. Safe to run again (ADD replaces an existing label).

ADD SENSITIVITY CLASSIFICATION TO dbo.candidates.full_name
    WITH (LABEL = 'Confidential', INFORMATION_TYPE = 'Name', RANK = MEDIUM);
ADD SENSITIVITY CLASSIFICATION TO dbo.candidates.email, dbo.candidates.phone
    WITH (LABEL = 'Confidential', INFORMATION_TYPE = 'Contact Info', RANK = MEDIUM);
ADD SENSITIVITY CLASSIFICATION TO dbo.candidates.date_of_birth
    WITH (LABEL = 'Confidential', INFORMATION_TYPE = 'Date Of Birth', RANK = MEDIUM);
ADD SENSITIVITY CLASSIFICATION TO dbo.candidates.pan_number
    WITH (LABEL = 'Highly Confidential', INFORMATION_TYPE = 'National ID', RANK = HIGH);
ADD SENSITIVITY CLASSIFICATION TO dbo.candidates.current_ctc_lpa, dbo.candidates.expected_ctc_lpa
    WITH (LABEL = 'Highly Confidential', INFORMATION_TYPE = 'Financial', RANK = HIGH);
GO
