# 🗄️ ShopNest Storage Locker

ShopNest's raw export (orders, product catalogue, reviews, product images) moved off a laptop into **Azure Storage**: a data-lake layout in Blob Storage with Data Lake Storage Gen2, access tiers and a lifecycle policy, short-lived share links, and delivery zones in **Table storage**. A Streamlit app shows it all.

![Screenshot of the app](docs/screenshot.png)

## The problem
ShopNest emails CSV exports around and keeps product photos on a shared drive. The data team needs one safe place for raw files that later pipelines can read, that costs less as data gets older, and that can share a single file with a partner without opening everything up.

## Features
- **Data-lake layout**: `bronze/shopnest/orders/year=2026/month=03/...` so tools read one month, not the year
- **Content types and metadata** on every upload
- **Access tiers** (Hot, Cool, Cold, Archive) set by a rule, plus a **lifecycle policy** that does it automatically
- **Share links** (user-delegation SAS): read-only, one file, expires in minutes, no account key involved
- **Table storage** for delivery zones: point lookup vs partition query vs filter scan
- **Flat vs hierarchical namespace**: renaming a folder takes 2 operations per file vs 1 in total
- **Keyless sign-in** with Microsoft Entra ID and data-plane RBAC roles

## Architecture
```
M1 export (csv · json · txt) ──upload.py──> Storage account (Data Lake Gen2)
                                              ├─ container lake/bronze/shopnest/...
                                              ├─ container images/products/*.svg
                                              └─ table deliveryzones
app.py (Streamlit) ──locker.py──Entra ID token──┘
```

## Tech stack
Python 3.12 · Azure Blob Storage · Data Lake Storage Gen2 · Azure Table storage · azure-storage-blob · azure-data-tables · azure-identity · Streamlit

## Run it
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    macOS: source .venv/bin/activate
pip install -r requirements.txt
az login
cp .env.example .env        # then fill in your storage account name
python upload.py            # needs M1's data/raw folder
streamlit run app.py
```

## What I learned
<!-- 3–5 bullets in your own words. Examples:
- Blob vs file share vs table vs queue: which job each one is for
- Why "folders" in a flat namespace are only name prefixes
- What the Archive tier saves and what it costs you when you need the data back
- Why a SAS link should be read-only, for one file, and short-lived -->

## Next steps
<!-- Which "Take it further" idea will you add? -->

---
Built while following [Build, Ship, Get Hired: The Data Projects Handbook](https://github.com/raushan1107) by Raushan Ranjan (MCT) · [RR Skillverse](https://rrskillverse.in)
