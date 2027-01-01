# API contract (v1)

Base URL `http://127.0.0.1:8000`. Interactive docs: `/docs`. All paths below except `/health` are under
`/api/v1`. Timestamps are UTC ISO 8601 with `Z`. Errors: `{"detail": "..."}`; validation errors also include
`"errors": [{"field", "message"}]` (submitted values are not echoed back).

| Status | Meaning |
|---|---|
| 400/422 | Invalid data (422 for schema/limit violations) |
| 401 | Missing, invalid or expired credentials |
| 403 | Authenticated but wrong role (enrollment needs admin) |
| 404 | Resource not found |
| 409 | Invalid status transition |
| 413 | Body larger than 512 KB |
| 429 | Rate limit exceeded |

## Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/health` | none | `{"status":"ok","version":"0.1.0"}` |
| POST | `/auth/login` | none | `{"username","password"}` → `{"access_token","token_type","expires_at","username"}` |
| GET | `/auth/me` | user | Current user |
| GET | `/devices` | user | Devices with derived `status` (NEVER_SEEN, ONLINE ≤90 s, STALE ≤10 min, OFFLINE, DISABLED) and collectors. Never includes tokens |
| POST | `/devices/enroll` | admin | `{"display_name","os"}` → 201 `{"device_id","display_name","agent_token"}` (token shown once) |
| POST | `/devices/{id}/revoke` | admin | Disables the device; its token stops working |
| POST | `/agent/heartbeat` | agent | `{"agent_version","collectors":{name: available\|unavailable\|disabled\|error},"queue_depth","dropped_events"}` |
| POST | `/agent/events` | agent | Batch of 1-100 events (below) |
| GET | `/incidents?status=&severity=&limit=&offset=` | user | Newest first (created_at, id). `limit` 1-100 (default 20) |
| GET | `/incidents/{id}` | user | Detail with `evidence`, `history`, `explanation` |
| PATCH | `/incidents/{id}/status` | user | `{"status":"INVESTIGATING\|RESOLVED\|OPEN","note":"..."}` (note ≤1000 chars) |
| GET | `/dashboard` | user | Device counts, open incidents by severity, counts by status, events in 24 h, 5 recent incidents |
| GET | `/events?device_id=&event_type=&limit=&offset=` | user | Read-only event list |
| GET | `/rules` | user | Rule catalogue |

Auth: `Authorization: Bearer <token>`. User tokens come from `/auth/login`; agent tokens start with `smagent_`.
Each kind is rejected on the other's routes.

Status transitions: OPEN → INVESTIGATING | RESOLVED; INVESTIGATING → RESOLVED | OPEN; RESOLVED → OPEN.
Anything else (including the same status) returns 409 and adds no history.

## Event ingestion example

```json
POST /api/v1/agent/events
Authorization: Bearer smagent_...
{
  "events": [{
    "client_event_id": "6f1c0c7e-1d8e-4d0e-9a55-1b8f0d4c2a11",
    "event_type": "process_observed",
    "source": "process_monitor",
    "observed_at": "2026-12-25T13:13:42Z",
    "is_test": false,
    "metadata": {"process_name": "notepad.exe", "pid": 1234}
  }]
}
```

Response:

```json
{"accepted": 1, "duplicates": 0,
 "results": [{"client_event_id": "6f1c...", "status": "accepted",
              "event_id": "cb5f...", "incident_ids": ["a801..."]}]}
```

Resending the same `client_event_id` returns `"status": "duplicate"` with the original `event_id` and creates
nothing. Event types: `process_observed`, `startup_change`, `failed_login`, `demo_event`. `source` must match
`^[a-z][a-z0-9_]{1,31}$`; `source="simulation"` and `demo_event` require `is_test=true`. Metadata: ≤4 KB, ≤20 keys
per object, depth ≤2, strings ≤256 chars, and no sensitive keys (password, cmdline, username, token, ...).
