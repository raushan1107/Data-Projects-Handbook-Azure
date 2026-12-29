# 📡 ShopNest Live Orders Monitor (Event Hubs + Fabric Real-Time Intelligence)

A real-time monitor for ShopNest's orders: events stream into **Azure Event Hubs**, a **Microsoft Fabric eventstream** lands them in an **Eventhouse**, and a **Real-Time Dashboard** shows orders per minute, payment failures and alerts within seconds, written in **KQL**.

![Screenshot of the dashboard](docs/screenshot.png)

## The problem
During a flash sale ShopNest's orders quadrupled, and ten minutes later the UPI payment provider failed. The daily pipeline (my previous project) showed both the next morning. The operations team needs to see this kind of thing while it is happening, not tomorrow.

## Features
- A **deterministic event stream**: 15 minutes, ~2,900 orders, a flash sale and a payment outage planted in it
- **Keyless producer**: `DefaultAzureCredential` + the *Azure Event Hubs Data Sender* role, no connection strings
- **Fabric eventstream** from Event Hubs to an **Eventhouse** (KQL database)
- **KQL** queries: per-minute bins, failure rates by payment method, rule-based alerts, built-in anomaly detection, ingestion delay
- A **Real-Time Dashboard** that refreshes itself
- An **answer sheet** (`local_twin.py`) that says exactly which minutes must raise alerts
- The same alert rule in **Azure Stream Analytics** SQL, for comparison

## Architecture
```
producer.py ──AMQP, Entra ID──> Event Hubs (evh-rrdata-…/orders)
                                     │  consumer group $Default
                           Fabric eventstream ──> Eventhouse: KQL database ── table orders_live
                                                                 │
                                          KQL queryset · Real-Time Dashboard (auto-refresh)
```

## Tech stack
Azure Event Hubs · Microsoft Fabric (Eventstream, Eventhouse, Real-Time Dashboard) · KQL · Python 3.12 · azure-eventhub

## Run it
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1    macOS: source .venv/bin/activate
pip install -r requirements.txt
python local_twin.py          # what the dashboard SHOULD show
python producer.py --dry-run  # the events, without Azure
az login
cp .env.example .env          # your Event Hubs namespace
python producer.py            # 15 minutes, live
```

## What I learned
<!-- 3–5 bullets in your own words. Examples:
- Batch vs stream: why the daily pipeline couldn't catch the outage
- Event time vs ingestion time, and why the query groups by event time
- What a tumbling window is
- How Event Hubs, Eventstream and Eventhouse split the work -->

## Next steps
<!-- Which "Take it further" idea will you add? -->

---
Built while following [Build, Ship, Get Hired: The Data Projects Handbook](https://github.com/raushan1107) by Raushan Ranjan (MCT) · [RR Skillverse](https://rrskillverse.in)
