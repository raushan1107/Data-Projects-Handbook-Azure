"""
tap_in.py - today's lesson, live: students tap their cards at the classroom door.

Run:  python tap_in.py             plays ten minutes in real time (the lesson starts after five)
      python tap_in.py --fast      the same events in about one minute, for testing
      python tap_in.py --dry-run   prints a summary and sends nothing

Events go to the CUSTOM ENDPOINT of a Fabric eventstream. It speaks the Event Hubs protocol, so this
is N3's producer with a different address, and there is no Event Hubs namespace to pay for by the hour.
You sign in with Microsoft Entra ID (az login): there is no key in this project.
"""

import csv
import json
import os
import sys
import time
from datetime import datetime, timezone
from itertools import groupby
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
sys.stdout.reconfigure(errors="replace")
LESSON = Path(__file__).parent / "data" / "live_lesson.csv"


def read_lesson() -> list[dict]:
    if not LESSON.exists():
        raise SystemExit("Run 'python make_data.py' first.")
    with LESSON.open(newline="", encoding="utf-8") as f:
        return [{**row, "offset_s": int(row["offset_s"]), "minutes_late": int(row["minutes_late"])} for row in csv.DictReader(f)]


def make_client():
    from azure.eventhub import EventHubProducerClient
    from azure.identity import DefaultAzureCredential
    namespace, hub = os.getenv("EVENTSTREAM_NAMESPACE", "").strip(), os.getenv("EVENTSTREAM_HUB", "").strip()
    if not namespace or not hub or "<" in namespace:
        raise SystemExit("Set EVENTSTREAM_NAMESPACE and EVENTSTREAM_HUB in .env (see step 7 on the project page).")
    return EventHubProducerClient(fully_qualified_namespace=namespace, eventhub_name=hub,
                                  credential=DefaultAzureCredential(exclude_interactive_browser_credential=True))


def play(client, taps: list[dict], speed: float = 1.0, sleep=time.sleep, clock=time.monotonic) -> int:
    """Send each tap when its moment comes. `sleep` and `clock` can be replaced in tests."""
    from azure.eventhub import EventData
    start, sent = clock(), 0
    for offset, group in groupby(taps, key=lambda t: t["offset_s"]):
        wait = offset / speed - (clock() - start)
        if wait > 0:
            sleep(wait)
        batch = client.create_batch()
        for tap in group:
            body = {k: v for k, v in tap.items() if k != "offset_s"}
            body["event_time"] = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
            batch.add(EventData(json.dumps(body)))
            sent += 1
        client.send_batch(batch)
        if sent % 10 == 0:
            print(f"  {offset // 60:02d}:{offset % 60:02d}  {sent} students in")
    return sent


if __name__ == "__main__":
    taps = read_lesson()
    late = sum(t["minutes_late"] > 0 for t in taps)
    print(f"Lesson of 15 March 2027: {len(taps)} of 120 students will tap in, {late} of them late")
    if "--dry-run" in sys.argv:
        raise SystemExit(0)
    try:
        with make_client() as client:
            total = play(client, taps, speed=10.0 if "--fast" in sys.argv else 1.0)
    except KeyboardInterrupt:
        raise SystemExit("\nStopped. Run the lesson again to send every tap (repeated taps are harmless).")
    except Exception as exc:
        raise SystemExit(f"Couldn't send: {str(exc).splitlines()[0]}\nCheck `az login`, the two EVENTSTREAM values "
                         "in .env, that the eventstream is published, and that you're a Member or Admin of the workspace.")
    print(f"Done: {total} taps sent. The {120 - total} missing students sent nothing. That's the point.")
