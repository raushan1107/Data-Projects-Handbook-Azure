"""
seed.py - load the job board's documents into Cosmos DB and show what it cost.

Run:  python seed.py      (safe to run again: upsert replaces items with the same id)
"""

from cosmos_store import JOBS, PROFILES, field_report, friendly_error, get_containers, get_settings, load_all, read_seed

try:
    containers = get_containers(get_settings())
    summary = load_all(containers)
except Exception as exc:
    raise SystemExit(f"❌ {friendly_error(exc)}")

for name in (JOBS, PROFILES):
    s = summary[name]
    print(f"{name:9} {s['items']:3} items upserted   {s['total_ru']:8.2f} RU   "
          f"(about {s['total_ru'] / s['items']:.1f} RU per item)")

print("\nFields in the job documents (no fixed schema):")
for row in field_report(read_seed(JOBS)):
    print(f"  {row['field']:22} in {row['in_documents']:2} of {row['of']}")
