# Database design (SQLite + SQLAlchemy 2)

The schema is created on backend start (`Base.metadata.create_all`). Foreign keys are enforced
(`PRAGMA foreign_keys=ON`), WAL mode is enabled, and all datetimes are stored as UTC.

```mermaid
erDiagram
    USERS ||--o{ INCIDENT_HISTORY : "changes"
    DEVICES ||--o{ EVENTS : "reports"
    DEVICES ||--o{ INCIDENTS : "has"
    INCIDENTS ||--o{ INCIDENT_EVENTS : "evidence"
    EVENTS ||--o{ INCIDENT_EVENTS : "is evidence for"
    INCIDENTS ||--o{ INCIDENT_HISTORY : "timeline"
```

| Table | Columns | Constraints / indexes |
|---|---|---|
| users | id (UUID), username, password_hash (Argon2), is_admin, enabled, created_at | username unique |
| devices | id, display_name, os, enrolled_at, last_seen_at, enabled, agent_token_hash (SHA-256), agent_version, collectors (JSON), queue_depth, dropped_events, heartbeat_alert_active | agent_token_hash unique |
| events | id (server UUID), device_id → devices, client_event_id, event_type, source, is_test, observed_at, received_at, metadata_json | unique (device_id, client_event_id); index (device_id, observed_at); index received_at |
| incidents | id, device_id → devices, rule_id, title, severity, status, summary, reason, guidance (JSON), is_simulated, created_at, updated_at, last_evidence_at, resolved_at | indexes on status, severity, updated_at, (device_id, rule_id) |
| incident_events | incident_id → incidents, event_id → events (RESTRICT) | unique (incident_id, event_id) |
| incident_history | id, incident_id → incidents, user_id → users (nullable = automated), previous_status, new_status, note, created_at | index incident_id |

## Retention

`purge_old_events` (hourly, or `python -m app.cli purge-events`) deletes events older than
`SM_RETENTION_DAYS` (30) **only if no incident references them**. The `RESTRICT` foreign key on
`incident_events.event_id` makes deleting referenced evidence impossible at the database level.
Incidents and history are kept until the database file is deleted.
