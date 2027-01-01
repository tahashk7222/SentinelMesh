# Test report

Last updated: 27 December 2026. Results below were actually executed unless marked **NOT RUN**.

## Environment where tests ran

| Item | Value |
|---|---|
| OS | Linux (cloud build workspace), x86-64 |
| Python | 3.13 |
| Packages | fastapi 0.168.4, SQLAlchemy 2.1.10, pydantic 2.14.4, PyJWT 2.15.1, argon2-cffi 25.1.0, uvicorn 0.58.0, pytest 9.2.0, httpx 0.29.0, psutil 7.2.2, requests 2.34.2 |

## Automated tests

| Suite | Command | Result |
|---|---|---|
| Backend | `pytest -q` in `backend/` | **58 passed** (build workspace); 51 passed on the Windows laptop before the sharing update |
| Agent | `pytest -q` in `windows-agent/` | **27 passed** |
| Android unit tests (`UnitTests.kt`) | `gradlew test` | **NOT RUN** yet (can be run in Android Studio) |
| Android data layer compile check | `kotlinc` 2.0.21 on `Models.kt`, `JsonParsers.kt`, `ApiClient.kt`, `Format.kt` (with an `org.json` stub) | **Compiled** (no errors) |
| Android full build | Android Studio on the Windows laptop | **Built and installed** on a Samsung SM-A307FN; APK generated |
| PowerShell scripts | Windows 11 laptop | setup, create-user, enroll-device, setup-agent, run-tests, start-backend, start-agent, connect-phone, start-tunnel-ssh **used successfully** |

Backend coverage by area: health; valid/invalid/unknown login; login rate limit; missing, garbage,
expired, wrong-secret and disabled-user tokens; admin-only enrollment; agent token shown once,
never listed, stored as a digest; wrong agent token, user token on agent routes, revoked device;
token in query string ignored; 413 body limit; valid ingestion; duplicates (across requests,
within a batch, isolated per device); 10 kinds of invalid payload; empty/oversized batch; future
timestamp; device identity from token; heartbeat status/collectors/validation; agent rate limit;
every rule's positive case, exact LOGIN threshold (4 vs 5), window edges, cross-device isolation,
grouping, simulated/real separation, CORR window, DEVICE-001 suppression and resume; incident
detail, 404s, full lifecycle with notes, reopen, 409 invalid transitions with no history added,
status validation, filters, pagination and sort, dashboard counts, rule catalogue, persistence
across restart, and retention that keeps evidence.

Agent coverage: envelope and stable UUIDs; refusal of sensitive fields; process baseline, PID reuse,
error tolerance; startup added/removed without paths; bounded queue overflow counting;
persistence with identical IDs; header-only auth; network error, 429/500/503 retry with identical
IDs; 401 keeps events; invalid event isolated from good ones; duplicates acknowledged; backoff growth
and reset; cleartext-to-remote refusal; all simulation scenarios labelled.

## Live integration run (build workspace, real processes)

1. Backend started with uvicorn on 127.0.0.1:8000; administrator created with the CLI (a weak password was
   rejected); device enrolled; agent token used by the agent.
2. `python -m agent check`: backend connection and token OK.
3. `python -m agent run`: process collector baselined 77 processes; a real process named `notepad.exe` was started;
   the agent logged it within one poll; the backend accepted the event and raised DEMO-001; heartbeats reported
   collectors `process: available`, `startup: unavailable` (Linux), `security_log: unavailable`.
4. `simulate login-burst` and `simulate correlation` raised LOGIN-001 (MEDIUM), STARTUP-001 (MEDIUM) and
   CORR-001 (HIGH), all flagged simulated.
5. DEVICE-001 was raised by the background task after the device stopped sending heartbeats between runs.

## Verified on the Windows laptop and phone (26-27 Dec 2026)

| Check | Result |
|---|---|
| Automated tests on Windows | 51 backend + 27 agent tests passed |
| Agent collectors | process: available (232-process baseline); startup: available (4 entries); security_log: unavailable (needs admin) |
| Real detection | Opening Notepad raised DEMO-001; a second launch was grouped into the same incident (2 evidence) |
| Heartbeat rule | DEVICE-001 raised after the laptop stopped reporting |
| Android app | Built in Android Studio, installed on a physical phone, signed in over USB (`adb reverse`) |
| Without cable | App signed in and worked through a public HTTPS link (localhost.run over SSH) |
| Cloudflare quick tunnel | Downloaded, but link request timed out on this network (`Client.Timeout exceeded`); browser could reach the API, so the service was slow rather than blocked. Backup tunnel used instead |

## Performance benchmark (`backend/benchmark.py`)

20,000 events across 5 devices (410 incidents created), in-process, build workspace, 50 runs each:

| Operation | Median (ms) | 95th percentile (ms) |
|---|---|---|
| Ingest a batch of 100 events, including rule evaluation | 60.7 | 67.0 |
| Dashboard | 5.1 | 5.8 |
| Incident list (20, newest first) | 5.6 | 6.2 |
| Incident list filtered (HIGH, 50) | 5.1 | 5.7 |
| Incident detail | 4.5 | 5.1 |
| Devices | 3.5 | 3.9 |

Batch duplicate lookup reduced ingest time from 77.3 to 60.7 ms per 100 events (21 %). The agent's
process scan takes a median 1.5 ms. Responses over 1 KB are gzip-compressed for slow links.

## Measured latency (controlled run)

Backend round trip for one `process_observed` event, including validation, storage, rule evaluation
and incident creation/grouping, over 30 runs on loopback: **median 4.8 ms, p90 5.4 ms, max 38.3 ms**.
End-to-end time from process start to incident is therefore dominated by the agent poll interval
(up to 5 s), plus up to 15 s until the phone's next automatic refresh.

## Security gate

- Secret scan of tracked files (`git grep -nE "smagent_[A-Za-z0-9_-]{20,}|SM_JWT_SECRET=[A-Za-z0-9_-]{20,}"`): **no matches**.
- `.env`, `*.local.json`, `*.db`, queue files and APKs are git-ignored and were not staged.
- Protected routes reject invalid credentials (tests above). The backend binds to 127.0.0.1 only.

## Still to verify

- [ ] Rebuild the app with the latest update (POST status changes, retry, longer timeouts) and resolve an incident from the phone
- [ ] View-only account signs in on a second phone and cannot change incidents
- [ ] `gradlew test` (Android unit tests)
