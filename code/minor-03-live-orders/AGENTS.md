# Notes for AI coding assistants

Project: ShopNest Live Orders Monitor. A Python producer streams order events into Azure Event Hubs; a Microsoft Fabric eventstream routes them into an Eventhouse (KQL database, table `orders_live`); a Real-Time Dashboard shows orders per minute, payment failures and alerts (DP-900 real-time analytics).

- Python 3.11+. Libraries pinned in `requirements.txt`: azure-eventhub, azure-identity, python-dotenv.
- `events.py` is deterministic (seed 2027): 15 minutes, flash sale in minutes 5-7, UPI outage in minutes 10-11. Don't add randomness without a seed: `local_twin.py` is the answer sheet and must stay reproducible.
- `producer.py` sends keyless with `DefaultAzureCredential`; the account needs "Azure Event Hubs Data Sender". Never add a connection string or SAS key to the producer. It starts on the next whole minute so 1-minute bins line up with `local_twin.py`.
- `send_live()` takes `sleep` and `now` as arguments so it can be tested with a fake clock and a fake client.
- KQL lives in `kql/queries.kql`, one query per blank-line-separated block, against table `orders_live`. Keep alert rules identical to `local_twin.py` (failure rate > 20% with >= 30 orders; orders > 2 x median).
- `asa/query.asaql` is a Stream Analytics comparison only; nothing deploys it.
