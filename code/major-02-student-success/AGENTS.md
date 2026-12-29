# Notes for AI coding assistants

Project: BrightPath Student Success Hub. Azure SQL (schema `hub` in the `brightpath` database) is mirrored into Fabric as `hub_mirror`; live card taps go through an eventstream custom endpoint into the Eventhouse table `attendance`, which a shortcut exposes in `hub_lakehouse`; the warehouse `hub_wh` joins them and scores risk; a semantic model with row-level security serves the report; `mentor_app.py` writes interventions back to Azure SQL.

- Python 3.11+. Entra ID only (`az login`): never add a key, a SAS connection string or a password.
- `hub_db.connect("azure" | "fabric")` is the only way to connect. Always use `?` parameters.
- The app READS risk from Fabric and WRITES interventions to Azure SQL through `hub.usp_log_intervention`. Mirrored tables are read-only.
- Never rebuild M3's tables in the `brightpath` database. Everything here lives in the `hub` schema.
- Absence is inferred: student x lesson (hub.sessions) with no tap. Don't add "absent" events.
- The term's dates are fixed (18 January to 15 March 2027) so numbers match the answer sheet. Join on `session_id`, not on `event_time`: live taps carry the real clock time.
- The risk rules exist twice: `warehouse/02_refresh_risk.sql` and `expected.py`. Change both, compare both dates (2027-03-12 and 2027-03-15), and keep every rule explainable in one sentence.
- Mirroring: keep a primary key on every table and avoid computed columns.
- Row-level security and masking in Azure SQL do NOT carry over to mirrored data. Set security again in Fabric.
- All people are fictional (example.com emails, 90000-range phones).
