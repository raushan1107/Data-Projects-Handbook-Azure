# Notes for AI coding assistants

Project: ShopNest Storage Locker. Uploads the M1 export into Azure Blob Storage as a data-lake layout, demonstrates access tiers, SAS links, Table storage and flat vs hierarchical namespaces (DP-900 non-relational data on Azure).

- Python 3.11+. Libraries pinned in `requirements.txt`: azure-storage-blob, azure-storage-file-datalake, azure-data-tables, azure-identity, python-dotenv, streamlit.
- Authentication is Microsoft Entra ID (`DefaultAzureCredential`). Never add an account key to code or `.env`. The only connection string allowed is the Azurite emulator's (`UseDevelopmentStorage=true`).
- The signed-in user needs the data-plane roles **Storage Blob Data Contributor** and **Storage Table Data Contributor** on the account. "Owner" alone is not enough for data.
- `locker.py` holds all storage logic; `app.py` is UI only; `upload.py` is the command-line upload.
- Containers stay private. Share single files with a user-delegation SAS (read-only, short expiry). Do not suggest public containers.
- Lake paths follow `bronze/shopnest/<dataset>/year=YYYY/month=MM/`. Keep that convention: N1 and N2 read from it.
- `lifecycle.json` is a management policy for `az storage account management-policy create`.
