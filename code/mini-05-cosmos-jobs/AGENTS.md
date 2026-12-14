# Notes for AI coding assistants

Project: RR Skillverse Careers job board on Azure Cosmos DB for NoSQL (DP-900 non-relational data). Jobs and candidate profiles are JSON documents; the app compares the request-unit (RU) cost of point reads, single-partition and cross-partition queries.

- Python 3.11+. Libraries pinned in `requirements.txt`: azure-cosmos, azure-identity, python-dotenv, streamlit.
- Authentication is Microsoft Entra ID (`DefaultAzureCredential`) with the Cosmos DB **data-plane** role "Cosmos DB Built-in Data Contributor". Never add an account key; `COSMOS_KEY` exists only for the local emulator.
- With Entra ID the code cannot create databases or containers (control plane). They are created in the portal: database `careers`, containers `jobs` (partition key `/city`) and `profiles` (partition key `/id`).
- `cosmos_store.py` holds all database logic; `app.py` is UI only; `seed.py` loads `data/*.json`.
- Use parameterised queries (`@name` parameters). Never format values into query strings.
- Read RU cost from `last_charge()` (the `x-ms-request-charge` header) after each call.
- Updates use ETags (`match_condition=IfNotModified`) and retry on 412. Keep it that way.
- Avoid GROUP BY in queries; aggregate with `SELECT VALUE COUNT(1)` or in Python.
