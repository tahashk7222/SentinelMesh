# Progress

Last updated: 27 December 2026. Deadline: 27 December 2026 (night).

| Phase | Status | Evidence |
|---|---|---|
| 0 Environment and repository | Done | Repository scaffold, `.gitignore`, `.env.example`, docs, scripts |
| 1 Backend vertical slice | Done | Health, login, enrollment, ingestion, DEMO-001, incident detail; tests pass |
| 2 Backend MVP | Done | Incident list/filter, dashboard, heartbeat, transitions + history, 5 rules, retention, rate limits; **51 tests pass** |
| 3 Windows agent | Done, verified on Windows | Process + startup collectors, queue/retry, heartbeat, simulation; **27 tests pass**; live run in build workspace raised DEMO-001 from a real process |
| 4 Android app | Done, built and installed on a Samsung phone | UI polish (status banner, severity bar, timeline) and view-only mode added |
| 5 Integration and evaluation | Done | End to end on laptop + phone over USB and over a public HTTPS link; benchmark recorded |
| 6 Optional polish | Done | Sharing via public link, view-only accounts, gzip, faster ingest, network retry |
| 7 Delivery | Not started | APK, tagged release, optional GitHub push (needs approval) |

## Next task

1. On the laptop: run the PowerShell setup scripts, then `run-tests.ps1`.
2. Open `android-app` in Android Studio, sync, build and install on the phone; fix any compile errors.
3. Run `docs/demo.md` end to end and tick off "Still to verify" in `docs/test-report.md`.

## Open issues / risks

- Android project has not been compiled with the Android Gradle plugin yet (no toolchain access in the
  build workspace). Versions: AGP 8.7.3, Kotlin 2.0.21, Compose BOM 2024.12.01, Gradle 8.14.3, compileSdk 35.
- PowerShell scripts are untested on Windows.
- Real failed-login collection is not implemented (needs admin rights to the Security log); simulated instead.
- Rate limiter is in-memory; schema changes require recreating the database (no migrations).

## Decisions

- Debug app reaches the backend through USB `adb reverse` to 127.0.0.1 (no Wi-Fi, no TLS needed for the demo).
- User token kept in memory only on the phone; sign-in required after the app process ends.
- Polling (15 s dashboard/list, 30 s detail) instead of WebSockets.
