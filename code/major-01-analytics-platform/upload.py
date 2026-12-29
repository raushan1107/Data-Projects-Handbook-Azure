"""
upload.py - put the three file sources in the lake, where ShopNest's systems would drop them.

Run:  python upload.py      (after make_sources.py and `az login`)
Files land under  lake/bronze/shopnest/platform/{orders,crm,returns}/
"""

import os
import sys
from pathlib import Path

from azure.core.exceptions import AzureError
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
from dotenv import load_dotenv

load_dotenv()
sys.stdout.reconfigure(errors="replace")
SOURCE = Path(__file__).parent / "data" / "lake"
TARGET = "bronze/shopnest/platform"


def blob_service() -> BlobServiceClient:
    conn_str = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "").strip()   # only for the Azurite emulator
    if conn_str:
        return BlobServiceClient.from_connection_string(conn_str)
    account = os.getenv("AZURE_STORAGE_ACCOUNT", "").strip()
    if not account:
        raise SystemExit("Set AZURE_STORAGE_ACCOUNT in .env (your M4 storage account).")
    return BlobServiceClient(f"https://{account}.blob.core.windows.net",
                             credential=DefaultAzureCredential(exclude_interactive_browser_credential=True))


def upload_all(service: BlobServiceClient) -> dict[str, int]:
    container = service.get_container_client("lake")
    counts: dict[str, int] = {}
    for path in sorted(p for p in SOURCE.rglob("*") if p.is_file()):
        name = path.relative_to(SOURCE).as_posix()
        container.upload_blob(f"{TARGET}/{name}", path.read_bytes(), overwrite=True)
        folder = name.split("/")[0]
        counts[folder] = counts.get(folder, 0) + 1
    return counts


if __name__ == "__main__":
    if not SOURCE.exists():
        raise SystemExit("Run 'python make_sources.py' first.")
    try:
        for folder, n in upload_all(blob_service()).items():
            print(f"lake/{TARGET}/{folder}/  {n} file(s)")
    except AzureError as exc:
        raise SystemExit(f"Upload failed: {str(exc).splitlines()[0]}\nCheck `az login`, the account name in .env, "
                         "and that you have the Storage Blob Data Contributor role (M4).")
