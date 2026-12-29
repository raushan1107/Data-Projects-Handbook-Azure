"""
upload.py - drop one day's orders file into the lake, the way ShopNest's shop system would.

Run:  python upload.py 2027-01-01        one day
      python upload.py all               all seven days
The file lands at  lake/bronze/shopnest/daily_orders/date=YYYY-MM-DD/orders.csv
"""

import os
import sys
from datetime import date
from pathlib import Path

from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient, ContentSettings
from dotenv import load_dotenv

load_dotenv()
HERE = Path(__file__).parent
DAILY = HERE / "data" / "daily"


def blob_service() -> BlobServiceClient:
    conn_str = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "").strip()   # only for the Azurite emulator
    if conn_str:
        return BlobServiceClient.from_connection_string(conn_str)
    account = os.getenv("AZURE_STORAGE_ACCOUNT", "").strip()
    if not account:
        raise SystemExit("Set AZURE_STORAGE_ACCOUNT in .env (your M4 storage account).")
    return BlobServiceClient(f"https://{account}.blob.core.windows.net",
                             credential=DefaultAzureCredential(exclude_interactive_browser_credential=True))


def blob_path(day: date) -> str:
    return f"bronze/shopnest/daily_orders/date={day.isoformat()}/orders.csv"


def upload_day(service: BlobServiceClient, day: date) -> str:
    source = DAILY / f"orders_{day.isoformat()}.csv"
    if not source.exists():
        raise SystemExit(f"No file {source.name}. Run 'python make_daily_files.py' first.")
    service.get_blob_client("lake", blob_path(day)).upload_blob(
        source.read_bytes(), overwrite=True, content_settings=ContentSettings(content_type="text/csv"))
    return blob_path(day)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python upload.py 2027-01-01   (or: python upload.py all)")
    try:
        days = (sorted(date.fromisoformat(p.stem.removeprefix("orders_")) for p in DAILY.glob("orders_*.csv"))
                if sys.argv[1] == "all" else [date.fromisoformat(sys.argv[1])])
    except ValueError:
        raise SystemExit(f"'{sys.argv[1]}' is not a date. Use the form 2027-01-01.")
    service = blob_service()
    for d in days:
        print(f"lake/{upload_day(service, d)}")
