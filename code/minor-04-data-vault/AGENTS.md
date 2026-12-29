# Notes for AI coding assistants

Project: RR Skillverse Careers Data Vault on Azure SQL Database. Candidate data protected with dynamic data masking, row-level security (filter + block predicates), role-based permissions with column-level UNMASK, sensitivity classification and auditing (DP-900 data security and governance).

- Python 3.11+. Libraries pinned in `requirements.txt`: mssql-python, azure-identity, python-dotenv, streamlit, pandas.
- Authentication is Microsoft Entra ID only (`DefaultAzureCredential` token). Never add a password to the connection string.
- `vault_data.py` is the single source of the fictional data. `sql/seed.sql` is GENERATED from it (`python vault_data.py`); never edit seed.sql by hand.
- `expected.py` must mirror the masks in `sql/schema.sql` and the rules in `sql/security.sql`. Change both together.
- Security lives in the DATABASE, not the app. Do not add WHERE clauses or Python filtering per user to app.py: the point is that one identical query returns different results per user.
- Demo users are created WITHOUT LOGIN and used through `vault.run_as()` (EXECUTE AS USER ... WITH COOKIE). Only names in `vault_data.DEMO_USERS` are allowed, because the name goes into SQL text.
- Re-running `schema.sql` must drop the security policy and predicate functions before the tables (SCHEMABINDING).
- All data is fictional: example.com emails, 90000-range phones, random PANs. Keep it that way.
