# Security and privacy

## Threat model

| Threat | Control | Verification |
|---|---|---|
| Unauthorized event injection | Per-device agent token required on `/agent/*`; device identity derived from the token, never from the body; extra fields rejected | `test_wrong_agent_token_and_user_token_cannot_ingest`, `test_device_identity_comes_from_token` |
| Credential misuse / theft | Agent tokens: 256-bit random, shown once, stored as SHA-256 digest, revocable. Passwords: Argon2 with strength rules, constant-time-style login for unknown users. User tokens: HS256, expire (default 120 min), checked against an enabled user on every request | `test_agent_token_stored_only_as_digest`, `test_revoked_device_is_rejected`, `test_expired_user_token_is_rejected`, `test_disabled_user_token_stops_working` |
| Token leakage via URLs or logs | Tokens accepted only in the `Authorization` header; never logged; never returned by list endpoints; Android keeps the user token in memory only | `test_token_in_query_string_is_not_accepted`, `test_agent_token_shown_once_and_never_listed` |
| Replay / duplicate submission | Unique `(device_id, client_event_id)`; duplicates acknowledged without new records or incidents; incidents grouped per device + rule + window | `test_duplicate_client_event_id_is_not_stored_twice`, `test_duplicate_inside_one_batch` |
| Malicious payloads | Strict schemas (UUIDs, enums, timezone-aware timestamps, source pattern); metadata size, depth, key and string limits; sensitive-key denylist; batch limit 100; 512 KB body limit; future timestamps rejected; ORM queries only | `test_invalid_payloads_are_rejected`, `test_oversized_body_rejected`, `test_future_timestamp_rejected` |
| Brute force / flooding | Login limited per client + username (10/min); agent requests limited per device (600/min) | `test_login_rate_limit`, `test_agent_rate_limit` |
| Wrong role | Enrollment, revocation and incident status changes require the admin role; view-only accounts get 403. Disabled users are rejected immediately | `test_enrollment_requires_admin`, `test_viewer_cannot_change_status_and_no_history_is_added`, `test_cli_creates_viewer_and_disables_user` |
| Public sharing link (optional tunnel mode) | Off by default. When started, Cloudflare Quick Tunnel provides HTTPS to the public; the backend still binds to 127.0.0.1. Share only view-only accounts and demo data; Ctrl+C ends access for everyone | docs/sharing.md |
| Network interception | Backend binds to 127.0.0.1 only; phone uses USB `adb reverse`. The agent refuses plain HTTP to non-loopback hosts. Release Android build allows no cleartext; debug allows cleartext to 127.0.0.1/localhost only | `test_config_rejects_cleartext_to_remote_host_and_bad_token`; `network_security_config.xml` |
| Local data exposure | Secrets in git-ignored `backend\.env` and `agent.local.json`; database file git-ignored; minimal fields collected; retention removes unreferenced events after 30 days | `.gitignore`; `test_retention_keeps_incident_evidence` |
| False positives | Every incident shows rule, evidence, reason, threshold rationale, guidance and an explicit "not proof of compromise" disclaimer; thresholds tested at exact boundaries; DEVICE-001 is labelled a connectivity signal | `test_login_threshold_boundary_four_vs_five`, `test_simulated_events_never_mix_with_real` |
| Excessive privileges | Agent runs as a normal user, read-only collectors, no elevation, no autostart, no process killing or registry writes | Code review: `windows-agent/agent/collectors/` |

## Data collected

| Field | Why it is needed |
|---|---|
| Process basename + PID | DEMO-001 matching and evidence |
| Startup entry name + location (not the command/path) | STARTUP-001 / CORR-001 |
| Failed-login count metadata (simulated only) | LOGIN-001 / CORR-001 |
| Heartbeat: agent version, collector availability, queue depth, dropped count | Device status, DEVICE-001, reliability |

**Never collected:** command lines, file paths or contents, usernames, passwords, keystrokes,
browsing history, documents. Telemetry is never sent to Claude, GitHub or any third party.

## Consent and cleanup

- The agent prints a monitoring notice and requires typing `YES`; stop it any time with Ctrl+C.
- USB debugging is enabled only with the phone owner's consent; afterwards run
  `scripts\disconnect-phone.ps1` and turn USB debugging off.
- To delete all data: stop the backend and delete `backend\sentinelmesh.db*`; delete
  `windows-agent\queue\` and `windows-agent\agent.local.json`. To disable one endpoint:
  `python -m app.cli revoke-device <id>`.
- Export only sanitized demo data (simulated events) in screenshots or reports.

## Secret scan

Before committing: `git grep -nE "smagent_[A-Za-z0-9_-]{20,}|SM_JWT_SECRET=[A-Za-z0-9_-]{20,}"` must return
nothing. This scan was run on the delivered repository (see test-report.md).
