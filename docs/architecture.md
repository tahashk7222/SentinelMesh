# Architecture

```mermaid
flowchart LR
    subgraph Laptop["Windows laptop (all local)"]
        A["Windows agent (Python)<br/>process + startup collectors<br/>queue, retry, heartbeat"]
        B["FastAPI backend<br/>127.0.0.1:8000"]
        D[("SQLite<br/>sentinelmesh.db")]
        A -- "HTTP over loopback<br/>Bearer agent token" --> B
        B --> D
    end
    P["Android app<br/>Kotlin + Jetpack Compose"] -- "USB adb reverse<br/>Bearer user token, polling" --> B
```

## Data path

1. **Collect.** The agent baselines running processes and startup entries, then polls (5 s / 30 s) and emits
   `process_observed` / `startup_change` events with a UUID `client_event_id`.
2. **Queue and send.** Events go into a bounded queue (5,000; oldest dropped and counted when full) and are sent in
   batches of up to 50 to `POST /api/v1/agent/events`. Network/5xx/429 errors are retried with exponential
   backoff (2 s → 60 s, jitter) using the same IDs; 422 batches are split so only invalid events are dropped;
   401/403 keep events and report a token problem. Unsent events are saved on Ctrl+C and resent next run.
3. **Validate and deduplicate.** The backend authenticates the agent token (device identity comes from the token),
   validates the schema and metadata limits, rejects future timestamps, and stores each event once
   (unique `device_id + client_event_id`, savepoint per event).
4. **Detect.** Each new event is evaluated by the rules in the same transaction. Detections create an incident or
   append evidence to the matching open one. A background task checks heartbeats every 30 s (DEVICE-001) and applies
   retention hourly.
5. **Review.** The Android app signs in, polls the dashboard and incident list every 15 s while visible, shows evidence
   and explanations, and changes status (`PATCH .../status`), which appends history in the same transaction.

## Components

| Component | Key files |
|---|---|
| Backend | `app/main.py` (factory, background loop, limits), `routes/` (HTTP), `services.py` (ingestion, incidents, transitions, dashboard, retention), `rules.py`, `models.py`, `schemas.py`, `security.py`, `cli.py` |
| Agent | `agent/__main__.py` (loop, CLI), `collectors/process.py`, `collectors/startup.py`, `queue.py`, `transport.py`, `simulate.py`, `config.py` |
| Android | `data/ApiClient.kt` (HttpURLConnection + org.json), `data/Repository.kt` (session, 401 handling), `ui/ViewModels.kt` (UiState), `ui/*Screen.kt`, `ui/AppRoot.kt` (navigation, polling) |

## Design decisions

- **Polling, not WebSockets**: simpler and sufficient for a single analyst (blueprint: WebSockets optional).
- **No Android networking or DI libraries**: fewer dependencies and version conflicts; the API surface is small.
- **`create_all` instead of migrations**: the schema is created on startup; a fresh database is the documented
  upgrade path for this prototype.
- **SHA-256 for agent tokens, Argon2 for passwords**: tokens are random 256-bit values (no brute-force risk, indexed
  lookup); passwords are low-entropy and need a slow hash.
