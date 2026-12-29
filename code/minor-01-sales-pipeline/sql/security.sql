-- security.sql - let the Data Factory sign in to this database as ITSELF (its managed identity),
-- with only the rights the pipeline needs. setup_db.py replaces ADF_NAME with your factory's name.

IF DATABASE_PRINCIPAL_ID('ADF_NAME') IS NULL
    CREATE USER [ADF_NAME] FROM EXTERNAL PROVIDER;   -- the factory's identity in Microsoft Entra ID
GO

-- The Copy activity: empty the staging table (TRUNCATE needs ALTER) and insert the file into it
GRANT SELECT, INSERT, ALTER ON SCHEMA::stg TO [ADF_NAME];

-- The Stored Procedure activity: run the load procedure, and nothing else.
-- It can write to dbo, dq and etl only THROUGH the procedure (ownership chaining, as in M3).
GRANT EXECUTE ON OBJECT::etl.usp_load_orders TO [ADF_NAME];
GO
