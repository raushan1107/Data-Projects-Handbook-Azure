"""
locker.py - everything that talks to ShopNest's Azure Storage account.

What this file teaches (DP-900, "Non-relational data on Azure"):
  1. Blob storage: containers, "folders", content types and metadata
  2. A data-lake layout (bronze / silver / gold) with date partitions
  3. Access tiers: Hot, Cool, Cold and Archive, and what each costs you
  4. Sharing one file safely with a short-lived SAS link
  5. Table storage: key-value entities, partition keys and row keys
  6. Flat namespace vs hierarchical namespace (Data Lake Storage Gen2)
"""

import csv
import io
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from azure.core.exceptions import HttpResponseError, ResourceExistsError, ResourceNotFoundError
from azure.data.tables import TableServiceClient
from azure.identity import DefaultAzureCredential
from azure.storage.blob import (BlobSasPermissions, BlobServiceClient, ContentSettings,
                                generate_blob_sas)
from dotenv import load_dotenv

load_dotenv()

HERE = Path(__file__).parent
LAKE = "lake"        # container for the data lake (bronze / silver / gold folders)
IMAGES = "images"    # container for product photos
ZONES_TABLE = "deliveryzones"

CONTENT_TYPES = {".csv": "text/csv", ".json": "application/json", ".txt": "text/plain",
                 ".svg": "image/svg+xml", ".parquet": "application/octet-stream"}


# ---------------------------------------------------------------------------
# 1. Settings and clients
# ---------------------------------------------------------------------------
def get_settings() -> dict:
    """Account name (normal use) or a connection string (the Azurite emulator)."""
    conn_str = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "").strip()
    account = os.getenv("AZURE_STORAGE_ACCOUNT", "").strip()
    if not conn_str and not account:
        raise RuntimeError("Missing settings: AZURE_STORAGE_ACCOUNT. "
                           "Copy .env.example to .env and fill in your storage account name.")
    source = Path(os.getenv("SOURCE_DIR", "../shopnest-data-shapes/data/raw"))
    if not source.is_absolute():
        source = (HERE / source).resolve()
    return {"account": account, "connection_string": conn_str, "source": source}


def clients(settings: dict) -> tuple[BlobServiceClient, TableServiceClient]:
    """One client for blobs and one for tables, signed in with Entra ID.

    Blobs and tables are different services in the same storage account,
    each with its own address: <account>.blob... and <account>.table...
    """
    if settings["connection_string"]:  # e.g. Azurite: UseDevelopmentStorage=true
        return (BlobServiceClient.from_connection_string(settings["connection_string"]),
                TableServiceClient.from_connection_string(settings["connection_string"]))
    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    account = settings["account"]
    return (BlobServiceClient(f"https://{account}.blob.core.windows.net", credential=credential),
            TableServiceClient(f"https://{account}.table.core.windows.net", credential=credential))


def ensure_containers(blobs: BlobServiceClient) -> None:
    """Create the two containers if they don't exist yet. Both are private."""
    for name in (LAKE, IMAGES):
        try:
            blobs.create_container(name)
        except ResourceExistsError:
            pass


# ---------------------------------------------------------------------------
# 2. Upload ShopNest's export into a data-lake layout
# ---------------------------------------------------------------------------
def monthly_order_files(orders_csv: Path) -> dict[str, bytes]:
    """Split M1's orders.csv into one CSV per month.

    Folders named year=2026/month=03 are a convention that Spark, Fabric and
    Data Factory understand: a query for March reads one folder, not the year.
    """
    with orders_csv.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        by_month: dict[str, list[dict]] = {}
        for row in reader:
            by_month.setdefault(row["order_date"][:7], []).append(row)
        fields = reader.fieldnames
    files = {}
    for month, rows in sorted(by_month.items()):
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        year, mm = month.split("-")
        files[f"bronze/shopnest/orders/year={year}/month={mm}/orders_{month}.csv"] = out.getvalue().encode("utf-8")
    return files


def product_svg(product: dict) -> bytes:
    """A simple placeholder 'photo' per product (real photos work exactly the same way)."""
    colours = {"Kitchen": "#f4a261", "Cleaning": "#2a9d8f", "Bedroom": "#8e7dbe", "Dining": "#e76f51", "Decor": "#457b9d"}
    fill = colours.get(product["category"], "#999999")
    name = product["name"].replace("&", "and")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="320" height="200">'
            f'<rect width="320" height="200" rx="16" fill="{fill}"/>'
            f'<text x="160" y="95" font-family="Arial" font-size="18" fill="white" text-anchor="middle">{name}</text>'
            f'<text x="160" y="125" font-family="Arial" font-size="13" fill="white" text-anchor="middle">'
            f'{product["product_id"]} · {product["category"]}</text></svg>').encode("utf-8")


def plan_uploads(source: Path) -> list[tuple[str, str, bytes]]:
    """Everything to upload, as (container, blob path, bytes)."""
    if not (source / "orders.csv").exists():
        raise FileNotFoundError(f"Can't find M1's export in {source}. Run 'python make_data.py' in your M1 "
                                "folder, or set SOURCE_DIR in .env.")
    plan = [(LAKE, path, data) for path, data in monthly_order_files(source / "orders.csv").items()]
    plan.append((LAKE, "bronze/shopnest/products/products.json", (source / "products.json").read_bytes()))
    for review in sorted((source / "reviews").glob("*.txt")):
        plan.append((LAKE, f"bronze/shopnest/reviews/{review.name}", review.read_bytes()))
    for product in json.loads((source / "products.json").read_text(encoding="utf-8")):
        plan.append((IMAGES, f"products/{product['product_id']}.svg", product_svg(product)))
    return plan


def upload_all(blobs: BlobServiceClient, source: Path) -> list[dict]:
    """Upload the plan. overwrite=True makes it safe to run again.

    One exception: a blob already moved to the Archive tier can't be
    overwritten while it is offline, so we skip it and say so.
    """
    ensure_containers(blobs)
    done = []
    for container, path, data in plan_uploads(source):
        suffix = Path(path).suffix
        row = {"container": container, "blob": path, "size_kb": round(len(data) / 1024, 1), "result": "uploaded"}
        try:
            blobs.get_blob_client(container, path).upload_blob(
                data, overwrite=True,
                content_settings=ContentSettings(content_type=CONTENT_TYPES.get(suffix, "application/octet-stream")),
                metadata={"source": "shopnest-export", "uploaded_by": "locker.py"},
            )
        except HttpResponseError as exc:
            if exc.error_code != "BlobArchived":
                raise
            row["result"] = "skipped (archived)"
        done.append(row)
    return done


def is_folder(blob) -> bool:
    """With a hierarchical namespace, folders are real and listings include them
    as empty marker blobs. We skip those: they have no data and no tier."""
    return (blob.get("metadata") or {}).get("hdi_isfolder") == "true"


def list_blobs(blobs: BlobServiceClient, container: str, prefix: str = "") -> list[dict]:
    """Every file (not folder) under a prefix, with its size, tier and content type."""
    rows = []
    for b in blobs.get_container_client(container).list_blobs(name_starts_with=prefix, include=["metadata"]):
        if is_folder(b):
            continue
        rows.append({"blob": b.name, "size_kb": round(b.size / 1024, 1), "tier": b.blob_tier or "(default)",
                     "content_type": b.content_settings.content_type})
    return rows


def folder_tree(blobs: BlobServiceClient, container: str, prefix: str = "", depth: int = 0) -> list[str]:
    """Draw 'folders' by asking for one level at a time (delimiter='/')."""
    lines = []
    for item in blobs.get_container_client(container).walk_blobs(name_starts_with=prefix, delimiter="/",
                                                                 include=["metadata"]):
        if not item.name.endswith("/") and is_folder(item):
            continue   # the folder itself also appears as a prefix ending in "/"
        name = item.name[len(prefix):]
        if name.endswith("/"):  # a "folder": really just a shared prefix
            lines.append("    " * depth + "📁 " + name)
            lines += folder_tree(blobs, container, item.name, depth + 1)
        else:
            lines.append("    " * depth + "📄 " + name)
    return lines


# ---------------------------------------------------------------------------
# 3. Access tiers: pay less for data you rarely read
# ---------------------------------------------------------------------------
def tier_plan(blob_name: str, today: datetime) -> str:
    """Our rule: this month and last = Hot; 2-5 months old = Cool; older = Archive."""
    if "/month=" not in blob_name:
        return "Hot"
    year = int(blob_name.split("year=")[1][:4])
    month = int(blob_name.split("month=")[1][:2])
    age = (today.year - year) * 12 + (today.month - month)
    return "Hot" if age <= 1 else "Cool" if age <= 5 else "Archive"


def apply_tiering(blobs: BlobServiceClient, today: datetime) -> list[dict]:
    """Move each monthly order file to the tier our rule says. Returns what changed."""
    changes = []
    container = blobs.get_container_client(LAKE)
    for b in container.list_blobs(name_starts_with="bronze/shopnest/orders/", include=["metadata"]):
        if is_folder(b):
            continue
        target = tier_plan(b.name, today)
        if (b.blob_tier or "Hot") != target:
            container.get_blob_client(b.name).set_standard_blob_tier(target)
            changes.append({"blob": b.name, "from": b.blob_tier or "Hot", "to": target})
    return changes


def try_read(blobs: BlobServiceClient, container: str, path: str) -> str:
    """Read the first line of a blob, or explain why we can't (Archive is offline)."""
    try:
        data = blobs.get_blob_client(container, path).download_blob().readall()
        return "✅ " + data.decode("utf-8", errors="replace").splitlines()[0][:120]
    except HttpResponseError as exc:
        if exc.error_code == "BlobArchived":
            return ("🧊 This blob is in the Archive tier, which is offline. To read it you must first "
                    "rehydrate it to Hot or Cool, which can take hours.")
        raise


# ---------------------------------------------------------------------------
# 4. Share one file for a short time (SAS)
# ---------------------------------------------------------------------------
def share_link(blobs: BlobServiceClient, settings: dict, container: str, path: str, minutes: int = 60) -> str:
    """A read-only link that stops working after `minutes`.

    Signed in with Entra ID, we ask Azure for a *user delegation key* and sign
    with that: no account key is ever needed. With the emulator we only have
    the account key, so we sign with it instead.
    """
    start = datetime.now(timezone.utc) - timedelta(minutes=5)   # allow for clock differences
    expiry = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    blob = blobs.get_blob_client(container, path)
    common = dict(account_name=blob.account_name, container_name=container, blob_name=path,
                  permission=BlobSasPermissions(read=True), start=start, expiry=expiry)
    if settings["connection_string"]:
        sas = generate_blob_sas(account_key=blobs.credential.account_key, **common)
    else:
        key = blobs.get_user_delegation_key(key_start_time=start, key_expiry_time=expiry)
        sas = generate_blob_sas(user_delegation_key=key, **common)
    return f"{blob.url}?{sas}"


# ---------------------------------------------------------------------------
# 5. Table storage: delivery zones as key-value entities
# ---------------------------------------------------------------------------
ZONES = [  # (state, pincode, city, delivery_days, cash_on_delivery)
    ("UttarPradesh", "201301", "Noida", 1, True), ("UttarPradesh", "201310", "Greater Noida", 2, True),
    ("UttarPradesh", "201001", "Ghaziabad", 2, True), ("UttarPradesh", "226001", "Lucknow", 3, True),
    ("Delhi", "110001", "New Delhi", 1, True), ("Delhi", "110017", "Saket", 1, True),
    ("Delhi", "110085", "Rohini", 2, True), ("Haryana", "122001", "Gurugram", 1, True),
    ("Haryana", "121001", "Faridabad", 2, True), ("Maharashtra", "400001", "Mumbai", 3, True),
    ("Maharashtra", "411001", "Pune", 3, True), ("Maharashtra", "440001", "Nagpur", 4, False),
    ("Karnataka", "560001", "Bengaluru", 3, True), ("Karnataka", "570001", "Mysuru", 4, False),
    ("Telangana", "500001", "Hyderabad", 3, True), ("TamilNadu", "600001", "Chennai", 4, True),
    ("WestBengal", "700001", "Kolkata", 4, True), ("Rajasthan", "302001", "Jaipur", 3, True),
    ("Rajasthan", "342001", "Jodhpur", 5, False), ("Kerala", "682001", "Kochi", 5, False),
]


def load_zones(tables: TableServiceClient) -> int:
    """Create the table and upsert every zone. PartitionKey + RowKey = the entity's address."""
    table = tables.create_table_if_not_exists(ZONES_TABLE)
    for state, pincode, city, days, cod in ZONES:
        table.upsert_entity({"PartitionKey": state, "RowKey": pincode,
                             "City": city, "DeliveryDays": days, "CashOnDelivery": cod})
    return len(ZONES)


def timed(fn):
    t0 = time.perf_counter()
    result = fn()
    return result, round((time.perf_counter() - t0) * 1000, 1)


def zone_point_lookup(tables: TableServiceClient, state: str, pincode: str):
    """Fastest possible read: both keys known, exactly one entity."""
    table = tables.get_table_client(ZONES_TABLE)
    try:
        return timed(lambda: dict(table.get_entity(partition_key=state, row_key=pincode)))
    except ResourceNotFoundError:
        return None, 0.0


def zones_in_state(tables: TableServiceClient, state: str):
    """A partition query: every entity in ONE partition, read from one place."""
    table = tables.get_table_client(ZONES_TABLE)
    return timed(lambda: [dict(e) for e in table.query_entities("PartitionKey eq @s", parameters={"s": state})])


def zones_without_cod(tables: TableServiceClient):
    """A filter on a normal property: every partition must be scanned."""
    table = tables.get_table_client(ZONES_TABLE)
    return timed(lambda: [dict(e) for e in table.query_entities("CashOnDelivery eq false")])


# ---------------------------------------------------------------------------
# 6. Flat vs hierarchical namespace: what does "rename a folder" cost?
# ---------------------------------------------------------------------------
def account_info(blobs: BlobServiceClient) -> dict:
    info = blobs.get_account_information()
    return {"sku": info.get("sku_name"), "kind": info.get("account_kind"),
            "hierarchical_namespace": info.get("is_hns_enabled", False)}


def rename_folder(blobs: BlobServiceClient, settings: dict, old: str, new: str) -> dict:
    """Rename a 'folder' in the lake container, and count the operations it took.

    With a hierarchical namespace (Data Lake Storage Gen2) folders are real:
    one atomic rename, however many files are inside. Without it, a folder is
    only a shared name prefix, so every blob must be copied and then deleted.
    """
    if not settings["connection_string"] and account_info(blobs)["hierarchical_namespace"]:
        from azure.storage.filedatalake import DataLakeServiceClient
        lake = DataLakeServiceClient(f"https://{settings['account']}.dfs.core.windows.net",
                                     credential=DefaultAzureCredential(exclude_interactive_browser_credential=True))
        directory = lake.get_file_system_client(LAKE).get_directory_client(old.rstrip("/"))
        _, ms = timed(lambda: directory.rename_directory(f"{LAKE}/{new.rstrip('/')}"))
        return {"namespace": "hierarchical", "operations": 1, "ms": ms}

    container = blobs.get_container_client(LAKE)
    names = [b.name for b in container.list_blobs(name_starts_with=old)]   # flat: no folder markers

    def copy_then_delete():
        for name in names:
            source = container.get_blob_client(name)
            target = container.get_blob_client(new + name[len(old):])
            props = source.get_blob_properties()
            target.upload_blob(source.download_blob().readall(), overwrite=True,
                               content_settings=props.content_settings, metadata=props.metadata)
            source.delete_blob()
    _, ms = timed(copy_then_delete)
    return {"namespace": "flat", "operations": 2 * len(names), "ms": ms}
