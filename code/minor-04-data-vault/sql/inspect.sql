-- inspect.sql - questions about the vault itself (the app's "Labels and audit" tab runs these)

-- name: Which columns are masked, and how?
SELECT OBJECT_SCHEMA_NAME(c.object_id) + '.' + OBJECT_NAME(c.object_id) AS table_name,
       c.name AS column_name, c.masking_function
FROM sys.masked_columns AS c
ORDER BY table_name, c.column_id;

-- name: Which columns are classified?
SELECT OBJECT_SCHEMA_NAME(sc.major_id) + '.' + OBJECT_NAME(sc.major_id) AS table_name,
       COL_NAME(sc.major_id, sc.minor_id) AS column_name,
       sc.label, sc.information_type, sc.rank_desc
FROM sys.sensitivity_classifications AS sc
ORDER BY sc.rank DESC, table_name, column_name;

-- name: Which security policies and predicates are on?
SELECT p.name AS policy, p.is_enabled, pr.predicate_type_desc, pr.operation_desc,
       OBJECT_NAME(pr.target_object_id) AS table_name, pr.predicate_definition
FROM sys.security_policies AS p
JOIN sys.security_predicates AS pr ON pr.object_id = p.object_id
ORDER BY table_name, pr.predicate_type_desc;

-- name: Who is in which role, and who may unmask what?
SELECT r.name AS role_name, m.name AS member_name
FROM sys.database_role_members AS drm
JOIN sys.database_principals AS r ON r.principal_id = drm.role_principal_id
JOIN sys.database_principals AS m ON m.principal_id = drm.member_principal_id
WHERE r.name IN ('placement_team', 'recruiter', 'analyst')
UNION ALL
SELECT 'UNMASK: ' + COALESCE(OBJECT_NAME(p.major_id) + '.' + COL_NAME(p.major_id, p.minor_id), 'whole database'),
       USER_NAME(p.grantee_principal_id)
FROM sys.database_permissions AS p
WHERE p.permission_name = 'UNMASK'
ORDER BY role_name, member_name;

-- name: Audit log: the latest 50 events (turn auditing on in the portal first; replace the URL)
-- The URL is your storage account, then sqldbauditlogs/<server name>/<database name>/
SELECT TOP (50) event_time, action_id, succeeded, database_principal_name,
       LEFT(statement, 200) AS statement, data_sensitivity_information
FROM sys.fn_get_audit_file('https://AUDIT_STORAGE.blob.core.windows.net/sqldbauditlogs/SQL_SERVER/careers_vault/', DEFAULT, DEFAULT)
ORDER BY event_time DESC;
