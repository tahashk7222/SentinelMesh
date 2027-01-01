# Detection rule catalogue

Rules are implemented in `backend/app/rules.py`. Each detection stores the rule ID, matched
evidence, reason, severity and recommended non-destructive checks. Simulated events are compared
only with simulated events. Incidents are grouped by **device + rule + simulated flag** while an
incident is not resolved and its latest evidence is inside the rule's window; new evidence is
appended instead of creating a new incident.

| Rule | Severity | Trigger | Window / grouping | Rationale |
|---|---|---|---|---|
| DEMO-001 | LOW | `process_observed` whose `process_name` is in `SM_DEMO_PROCESS_NAMES` (default `notepad.exe`, case-insensitive) | group 10 min | Demonstration-only rule proving the real event → incident pipeline with a harmless process |
| STARTUP-001 | MEDIUM | `startup_change` with `change="added"` relative to the agent's baseline | group 60 min | Installers often add several entries at once; a startup addition is a review indicator, not malware |
| LOGIN-001 | MEDIUM | ≥ 5 `failed_login` events for the same device with `observed_at` in the 5 minutes up to the newest one (inclusive) | group 15 min | Above normal typing mistakes; exactly 5 triggers, 4 does not |
| DEVICE-001 | LOW | Enabled, previously seen device with no heartbeat for more than 90 s (3 × 30 s), checked every 30 s | one alert until the device reports again | Avoids alerting on one late heartbeat; explicitly a connectivity signal |
| CORR-001 | HIGH | A startup addition and ≥ 5 failed logins for the same device within 10 minutes | group 30 min | Links activity plausibly from one session; HIGH = review priority, not confirmed compromise |

## Test coverage

| Rule | Positive | Benign / boundary | Isolation / dedup |
|---|---|---|---|
| DEMO-001 | `test_demo_process_creates_one_low_incident` | `test_demo_rule_is_case_insensitive_and_ignores_benign` | `test_repeat_demo_launches_are_grouped`, `test_resolved_incident_is_not_reused` |
| STARTUP-001 | `test_startup_added_is_medium_and_removed_is_ignored` | removed entries ignored | grouping via `record_detection` |
| LOGIN-001 | `test_login_threshold_boundary_four_vs_five` | `test_login_failures_outside_window_do_not_count` | `test_login_failures_are_isolated_per_device`, `test_further_failures_extend_existing_incident` |
| DEVICE-001 | `test_missed_heartbeats_raise_one_alert_until_device_returns` | `test_never_seen_device_does_not_alert` | suppression until heartbeat resumes |
| CORR-001 | `test_correlation_rule_raises_high` | `test_correlation_needs_both_within_ten_minutes` | per device, per simulated flag |

**Limitation:** events that arrive very late and out of order can be evaluated after the window
has passed. Real failed-login collection requires administrator access to the Windows Security
log and is not implemented; LOGIN-001 and CORR-001 are demonstrated with labelled simulations.
No precision/recall figures are reported because no ground-truth dataset exists.
