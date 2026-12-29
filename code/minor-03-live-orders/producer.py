"""
producer.py - play ShopNest's 15 minutes of orders into Azure Event Hubs, in real time.

Run:  python producer.py --dry-run     no Azure: write data/events.jsonl and show what would be sent
      python producer.py               send for real (about 15 minutes; Ctrl+C stops it)

Sign-in is keyless (az login). Your account needs the role "Azure Event Hubs Data Sender"
on the namespace: Owner or Contributor alone is NOT enough to send data.
"""

import argparse
import json
import os
import time
from datetime import datetime, timedelta, timezone
from itertools import groupby
from pathlib import Path

from dotenv import load_dotenv

import events

load_dotenv()
HERE = Path(__file__).parent


def stamp(evs: list[dict], start: datetime) -> list[dict]:
    """Turn offset_s into a real event_time (UTC, ISO 8601), the column every query groups by."""
    return [{"event_time": (start + timedelta(seconds=e["offset_s"])).isoformat(timespec="milliseconds"),
             **{k: v for k, v in e.items() if k != "offset_s"}} for e in evs]


def dry_run(evs: list[dict]) -> Path:
    start = datetime(2027, 1, 8, 4, 30, tzinfo=timezone.utc)      # 10:00 in India
    out = HERE / "data" / "events.jsonl"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        for e in stamp(evs, start):
            f.write(json.dumps(e) + "\n")
    return out


def make_client():
    from azure.eventhub import EventHubProducerClient          # imported here so --dry-run needs no Azure library
    from azure.identity import DefaultAzureCredential
    namespace = os.getenv("EVENTHUB_NAMESPACE", "").strip()
    hub = os.getenv("EVENTHUB_NAME", "orders").strip()
    if not namespace:
        raise SystemExit("Set EVENTHUB_NAMESPACE in .env, for example evh-rrdata-priya.servicebus.windows.net")
    if not namespace.endswith(".servicebus.windows.net"):
        namespace += ".servicebus.windows.net"
    return EventHubProducerClient(fully_qualified_namespace=namespace, eventhub_name=hub,
                                  credential=DefaultAzureCredential(exclude_interactive_browser_credential=True))


def send_live(evs: list[dict], client, sleep=time.sleep, now=lambda: datetime.now(timezone.utc)) -> int:
    """Send each second's events when that second arrives, so event_time is close to 'now'."""
    from azure.eventhub import EventData
    start = (now() + timedelta(minutes=1)).replace(second=0, microsecond=0)   # the next whole minute, so the
    print(f"Starting at {start:%H:%M:%S} UTC ({(start - now()).total_seconds():.0f} s from now)")  # bins line up
    sleep(max(0.0, (start - now()).total_seconds()))
    sent = 0
    with client:
        for second, group in groupby(stamp(evs, start), key=lambda e: int(
                (datetime.fromisoformat(e["event_time"]) - start).total_seconds())):
            wait = (start + timedelta(seconds=second) - now()).total_seconds()
            if wait > 0:
                sleep(wait)
            batch = client.create_batch()
            for e in group:
                batch.add(EventData(json.dumps(e)))
                sent += 1
            client.send_batch(batch)
            if second % 60 == 0:
                print(f"minute {second // 60:>2}: {sent:,} events sent")
    return sent


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--dry-run", action="store_true", help="write data/events.jsonl instead of sending")
    args = parser.parse_args()
    evs = events.generate()
    if args.dry_run:
        path = dry_run(evs)
        print(f"Wrote {len(evs):,} events to {path.relative_to(HERE)}. First one:")
        print(path.read_text(encoding="utf-8").splitlines()[0])
    else:
        try:
            total = send_live(evs, make_client())
            print(f"Done: {total:,} events sent.")
        except KeyboardInterrupt:
            print("\nStopped.")
        except Exception as exc:
            text = str(exc)
            if "Unauthorized" in text or "401" in text or "InvalidSignature" in text:
                raise SystemExit("🔑 Not allowed to send. Give your account the role 'Azure Event Hubs Data Sender' on "
                                 "the namespace (Access control (IAM)), wait two minutes, then try again.")
            if "getaddrinfo" in text or "Name or service not known" in text or "No such host" in text:
                raise SystemExit("🌐 Namespace not found. Check EVENTHUB_NAMESPACE in .env.")
            if "could not be found" in text or "NotFound" in text:
                raise SystemExit("🔍 No event hub with that name. Check EVENTHUB_NAME in .env (default: orders).")
            raise
