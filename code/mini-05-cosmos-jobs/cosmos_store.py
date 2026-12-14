"""
cosmos_store.py - everything that talks to the RR Skillverse Careers job board in Azure Cosmos DB.

What this file teaches (DP-900, "Non-relational data on Azure"):
  1. Documents: JSON items that don't all share the same fields
  2. Partition keys: why /city decides which reads are cheap
  3. Request units (RU): the "price tag" Cosmos DB puts on every operation
  4. Point read vs single-partition query vs cross-partition query
  5. Optimistic concurrency with ETags (two people editing the same item)
"""

import json
import os
from pathlib import Path

from azure.core import MatchConditions
from azure.cosmos import CosmosClient, PartitionKey
from azure.cosmos.exceptions import CosmosHttpResponseError, CosmosResourceNotFoundError
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

load_dotenv()

HERE = Path(__file__).parent
JOBS, PROFILES = "jobs", "profiles"
PARTITION_KEYS = {JOBS: "/city", PROFILES: "/id"}


# ---------------------------------------------------------------------------
# 1. Settings and client
# ---------------------------------------------------------------------------
def get_settings() -> dict:
    endpoint = os.getenv("COSMOS_ENDPOINT", "").strip()
    if not endpoint:
        raise RuntimeError("Missing settings: COSMOS_ENDPOINT. "
                           "Copy .env.example to .env and fill in your account's URI.")
    return {"endpoint": endpoint,
            "database": os.getenv("COSMOS_DATABASE", "careers").strip() or "careers",
            "key": os.getenv("COSMOS_KEY", "").strip()}   # ONLY for the local emulator


def get_containers(settings: dict) -> dict:
    """Return {'jobs': ContainerProxy, 'profiles': ContainerProxy}.

    With Entra ID (the normal way) the database and containers must already
    exist: you created them in the portal. Data-plane roles can read and
    write items, but creating databases is a control-plane job.
    """
    if settings["key"]:  # local emulator only
        client = CosmosClient(settings["endpoint"], credential=settings["key"])
        db = client.create_database_if_not_exists(settings["database"])
        return {name: db.create_container_if_not_exists(name, partition_key=PartitionKey(path=pk))
                for name, pk in PARTITION_KEYS.items()}
    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    db = CosmosClient(settings["endpoint"], credential=credential).get_database_client(settings["database"])
    return {name: db.get_container_client(name) for name in PARTITION_KEYS}


def last_charge(container) -> float:
    """Every response carries its cost in RUs in the x-ms-request-charge header."""
    headers = container.client_connection.last_response_headers
    return round(float(headers.get("x-ms-request-charge", 0)), 2)


# ---------------------------------------------------------------------------
# 2. Load the documents
# ---------------------------------------------------------------------------
def read_seed(name: str) -> list[dict]:
    return json.loads((HERE / "data" / f"{name}.json").read_text(encoding="utf-8"))


def load_all(containers: dict) -> dict:
    """Upsert every job and profile. Upsert = insert, or replace if the id exists."""
    summary = {}
    for name in (JOBS, PROFILES):
        total = 0.0
        for item in read_seed(name):
            containers[name].upsert_item(item)
            total += last_charge(containers[name])
        summary[name] = {"items": len(read_seed(name)), "total_ru": round(total, 2)}
    return summary


def field_report(items: list[dict]) -> list[dict]:
    """Which fields appear, and in how many documents? (No fixed schema!)"""
    counts: dict[str, int] = {}
    for item in items:
        for key in item:
            if not key.startswith("_"):   # skip system fields like _etag, _ts
                counts[key] = counts.get(key, 0) + 1
    return [{"field": k, "in_documents": v, "of": len(items)}
            for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


# ---------------------------------------------------------------------------
# 3. Three ways to read, and what each costs
# ---------------------------------------------------------------------------
def point_read(container, item_id: str, partition_value: str) -> tuple[dict | None, float]:
    """The cheapest read in Cosmos DB: id + partition key. About 1 RU for a small item."""
    try:
        item = container.read_item(item=item_id, partition_key=partition_value)
        return item, last_charge(container)
    except CosmosResourceNotFoundError:
        return None, last_charge(container)


def run_query(container, query: str, parameters: list[dict] | None = None,
              partition_value: str | None = None) -> tuple[list[dict], float]:
    """Run a query and add up the RUs of every page of results.

    With partition_value: the query goes to ONE partition.
    Without it: Cosmos DB must ask every partition (a cross-partition query).
    """
    options = {"partition_key": partition_value} if partition_value is not None \
        else {"enable_cross_partition_query": True}
    pages = container.query_items(query=query, parameters=parameters or [], **options).by_page()
    items, total = [], 0.0
    for page in pages:
        items.extend(page)
        total += last_charge(container)
    return items, round(total, 2)


def jobs_in_city(container, city: str, skill: str):
    """Single-partition query: the partition key is in the filter."""
    return run_query(container,
                     "SELECT j.id, j.title, j.company, j.type, j.skills FROM j "
                     "WHERE j.city = @city AND ARRAY_CONTAINS(j.skills, @skill)",
                     [{"name": "@city", "value": city}, {"name": "@skill", "value": skill}],
                     partition_value=city)


def jobs_anywhere(container, skill: str):
    """Cross-partition query: no city given, so every partition is asked."""
    return run_query(container,
                     "SELECT j.id, j.title, j.company, j.city, j.type FROM j "
                     "WHERE ARRAY_CONTAINS(j.skills, @skill)",
                     [{"name": "@skill", "value": skill}])


def count_by_type(container, job_type: str):
    """An aggregate across all partitions. VALUE returns a bare number, not an object."""
    items, ru = run_query(container, "SELECT VALUE COUNT(1) FROM j WHERE j.type = @t",
                          [{"name": "@t", "value": job_type}])
    return (sum(items) if items else 0), ru   # each partition may return its own partial count


# ---------------------------------------------------------------------------
# 4. Match a candidate to jobs, and apply (with ETags)
# ---------------------------------------------------------------------------
def matches_for(containers: dict, profile_id: str) -> tuple[list[dict], float]:
    """Jobs in the candidate's cities, of a type they want, needing at least one of their skills."""
    profile, ru = point_read(containers[PROFILES], profile_id, profile_id)
    if profile is None:
        return [], ru
    jobs, ru2 = run_query(containers[JOBS],
                          "SELECT j.id, j.title, j.company, j.city, j.type, j.skills FROM j "
                          "WHERE ARRAY_CONTAINS(@cities, j.city) AND ARRAY_CONTAINS(@types, j.type) "
                          "AND EXISTS(SELECT VALUE s FROM s IN j.skills WHERE ARRAY_CONTAINS(@skills, s))",
                          [{"name": "@cities", "value": profile["preferred_cities"]},
                           {"name": "@types", "value": profile["looking_for"]},
                           {"name": "@skills", "value": profile["skills"]}])
    for job in jobs:
        common = [s for s in job["skills"] if s in profile["skills"]]
        job["match"] = f"{len(common)}/{len(job['skills'])} skills"
        job["score"] = len(common) / len(job["skills"])
    jobs.sort(key=lambda j: (-j["score"], j["id"]))
    return jobs, round(ru + ru2, 2)


def _append_with_etag(container, item_id: str, partition_value: str, field: str, value: str,
                      attempts: int = 3) -> tuple[bool, float]:
    """Read, change, write back ONLY IF nobody changed it in between (ETag check).

    If someone else saved first, Cosmos DB answers 412 (precondition failed):
    we read the fresh copy and try again, so nobody's change is lost.
    """
    ru = 0.0
    for _ in range(attempts):
        item = container.read_item(item=item_id, partition_key=partition_value)
        ru += last_charge(container)
        if value in item.get(field, []):
            return False, round(ru, 2)          # already there: nothing to do
        item.setdefault(field, []).append(value)
        try:
            container.replace_item(item=item_id, body=item, etag=item["_etag"],
                                   match_condition=MatchConditions.IfNotModified)
            ru += last_charge(container)
            return True, round(ru, 2)
        except CosmosHttpResponseError as exc:
            if exc.status_code != 412:
                raise
    raise RuntimeError("The item kept changing while we tried to save it. Try again.")


def apply(containers: dict, profile_id: str, job_id: str, city: str) -> dict:
    """Record an application on the job AND on the profile.

    These are two items in two containers, so this is NOT one transaction:
    Cosmos DB transactions only cover items in the same partition.
    """
    added_job, ru1 = _append_with_etag(containers[JOBS], job_id, city, "applicants", profile_id)
    added_profile, ru2 = _append_with_etag(containers[PROFILES], profile_id, profile_id, "applied", job_id)
    return {"new_application": added_job or added_profile, "ru": round(ru1 + ru2, 2)}


def friendly_error(exc: Exception) -> str:
    text = str(exc)
    if "RBAC" in text or "does not have required" in text:
        return ("Your account can sign in but has no data-plane role on this Cosmos DB account. "
                "Run the role-assignment command from step 6 on the project page, wait a minute, try again.")
    if isinstance(exc, CosmosResourceNotFoundError) or "NotFound" in text:
        return "Database or container not found. Check COSMOS_DATABASE in .env and the container names (jobs, profiles)."
    if "429" in text or "TooManyRequests" in text:
        return "Too many requests: you used up this second's RUs. Wait a moment and try again."
    if "CredentialUnavailable" in text or "az login" in text:
        return "Not signed in. Run `az login` in this terminal, then restart the app."
    if "getaddrinfo" in text or "Name or service not known" in text:
        return "Can't find that account. Check COSMOS_ENDPOINT in .env (https://<account>.documents.azure.com:443/)."
    return text
