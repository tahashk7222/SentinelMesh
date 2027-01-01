# SentinelMesh

**Mobile-Based Endpoint Security Monitoring and Incident Response System**
**Software Engineering Group Project · BS Cyber Security · UET Lahore**

Developed collaboratively by **[Taha Ahmad](https://github.com/tahashk7222)** and **[Atta ul Islam](https://github.com/attaghuman4)**.

SentinelMesh is a small, local-first, educational security monitoring platform. A Python agent
collects a limited amount of Windows endpoint telemetry, a FastAPI backend evaluates explicit
detection rules, and a native Android app lets an analyst review, investigate and resolve incidents.

> It is **not** an antivirus or enterprise EDR. Incidents are evidence-based indicators for
> review, never proof of compromise. Nothing is blocked, deleted or changed on the endpoint.

```
Windows agent ──(token, REST)──> FastAPI backend ──> SQLite
 (process + startup              (validate, dedupe,      │
  collectors, heartbeat)          rules, incidents)      │
                                        ▲                │
Android app (Kotlin/Compose) ──(login, REST polling)─────┘
```

## Team & Contributors

SentinelMesh is a collaborative Software Engineering group project developed at UET Lahore.

- **[Taha Ahmad](https://github.com/tahashk7222)** — Project contributor
- **[Atta ul Islam](https://github.com/attaghuman4)** — Project contributor

Both contributors are credited for the group project.

## Features (MVP)

| Area | What works |
|---|---|
| Agent | Visible-terminal agent with consent notice; process-start collector (name + PID only); read-only startup (Run key) collector; heartbeat every 30 s with collector status; bounded queue with retry/backoff and drop counters; labelled simulation generator |
| Backend | Login with expiring tokens; per-device revocable agent tokens (stored as SHA-256 digests); validated, deduplicated event ingestion; 5 detection rules; incident grouping; status workflow with history; dashboard; retention that never deletes incident evidence; rate limits |
| Rules | DEMO-001 (demo process), STARTUP-001 (new startup entry), LOGIN-001 (≥5 failed logins / 5 min), DEVICE-001 (3 missed heartbeats), CORR-001 (startup change + failed logins / 10 min) |
| Android | Login, dashboard, incident list with status/severity filters, incident detail (evidence, explanation, guidance, timeline), Start investigating / Resolve / Reopen with notes, devices with heartbeat status and collectors, settings with rule catalogue and limitations |

## Requirements

- Windows 10/11, **Python 3.10+** (tested with 3.13), Git
- **Android Studio** (for building the APK; includes the JDK, Android SDK and `adb`)
- An Android phone (Android 8.0+) with USB debugging enabled and a USB cable

## Quick start (Windows PowerShell)

Open PowerShell **in the project folder**. Allow local scripts for this window first:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

**1. Backend (first time)**

```powershell
.\scripts\setup-backend.ps1              # venv + dependencies + backend\.env with random secret
.\scripts\create-user.ps1 atta           # choose a password: 10+ chars, upper+lower case, a digit
.\scripts\enroll-device.ps1 "Atta-Laptop"  # saves the agent token into windows-agent\agent.local.json
.\scripts\setup-agent.ps1
```

**2. Run (three terminals)**

```powershell
# Terminal 1
.\scripts\start-backend.ps1               # http://127.0.0.1:8000  (docs at /docs)
# Terminal 2
.\scripts\start-agent.ps1                 # type YES to confirm monitoring
# Terminal 3: phone over USB
.\scripts\connect-phone.ps1               # adb reverse tcp:8000 tcp:8000
```

**3. Android app**

Open the `android-app` folder in Android Studio, wait for Gradle sync, connect the phone, and press
**Run ▶**. (Or **Build → Build App Bundle(s) / APK(s) → Build APK(s)**. The APK is written to
`android-app/app/build/outputs/apk/debug/app-debug.apk`.)
Sign in with the user from step 1. Leave the backend address as `http://127.0.0.1:8000`.

**4. See it work**

Open **Notepad** on the laptop. Within about 5 seconds the agent logs it, the backend raises
**DEMO-001**, and the incident appears on the phone (tap the refresh icon or wait 15 s).

See **[docs/demo.md](docs/demo.md)** for the full presentation script.

## Sharing the app with others (public link)

`.\scripts\start-tunnel.ps1` creates a temporary `https://….trycloudflare.com` link to your backend.
Give people the APK, the link and a **view-only** account (`.\scripts\create-user.ps1 friend -Viewer`).
For the fastest connections use Same Wi-Fi mode (`start-backend-lan.ps1`) or ngrok (`start-tunnel-ngrok.ps1`;
a free account gives a link that never changes). If Cloudflare times out on your network, use the backup `.\scripts\start-tunnel-ssh.ps1` (localhost.run over
the SSH built into Windows). View-only users can review incidents but cannot change them. Full guide and risks:
[docs/sharing.md](docs/sharing.md).

## Performance

`backend\.venv\Scripts\python backend\benchmark.py` measures the API with 20,000 events: every screen
responds in about 5 ms (median) and 100 events are ingested in about 61 ms. See docs/test-report.md.

## Running tests

```powershell
.\scripts\run-tests.ps1      # backend (58 tests) + agent (27 tests)
```

Android unit tests: in Android Studio, right-click `app/src/test` → **Run Tests**, or `.\gradlew test`
inside `android-app`.

## Project layout

```
backend/        FastAPI app (app/), detection rules, admin CLI, pytest suite
windows-agent/  Python agent (collectors, queue, transport, simulation) and tests
android-app/    Native Kotlin + Jetpack Compose app (Gradle wrapper included)
docs/           architecture, API, database, rules, security, tests, demo, progress
scripts/        PowerShell helpers for setup, running and the demo (no hidden installs)
```

## Configuration

Backend settings live in `backend\.env` (created by the setup script; see `.env.example`).
Agent settings live in `windows-agent\agent.local.json` (see `agent.example.json`). Both files are
git-ignored because they contain secrets.

## Security and privacy

- Backend binds to **127.0.0.1 only**; the phone reaches it through USB `adb reverse`.
- The agent never collects command lines, file contents, usernames, passwords, keystrokes or browsing history; the backend also rejects such fields.
- Agent tokens are high-entropy, revocable, shown once, and stored only as digests. User passwords use Argon2.
- Simulated events are labelled (`source=simulation`, `is_test=true`) and never mixed with real telemetry.

Details: [docs/security.md](docs/security.md).

## Known limitations

- Failed-login telemetry needs the Windows Security event log (administrator rights), so LOGIN-001 and CORR-001 are demonstrated with labelled simulated events.
- Single administrator account; no multi-user roles beyond admin/non-admin.
- The phone polls (every 15 s) instead of receiving push updates.
- The rate limiter is in memory and resets when the backend restarts.
- The debug build allows plain HTTP to `127.0.0.1` only (USB forwarding); the release configuration allows HTTPS only.

## Documentation

[Architecture](docs/architecture.md) · [API](docs/api.md) · [Database](docs/database.md) ·
[Detection rules](docs/detection-rules.md) · [Security & threat model](docs/security.md) ·
[Test report](docs/test-report.md) · [Demo script](docs/demo.md) · [Progress](docs/PROGRESS.md)
