# SentinelMesh: engineering context for AI coding sessions

Read `docs/PROGRESS.md` first: it records verified results, open issues and the next task.
The specification is the SentinelMesh blueprint (revision 24 Dec 2026). Atta ul Islam supervises;
do not change scope, add paid services, or expose the backend publicly without his approval.

## Scope guardrails
- Educational, local-first monitoring. No kernel drivers, malware scanning, remote commands,
  automated blocking/remediation, covert installs, autostart, or collection of command lines,
  usernames, passwords, file contents, keystrokes or browsing history.
- Agent runs only in a visible terminal after an explicit YES. Synthetic events must carry
  `source="simulation"` and `is_test=true` and are never mixed with real data.
- Ask before installing system software, changing firewall/security settings, pushing to GitHub,
  or collecting telemetry on a device.

## Commands
| Task | Command (from the component folder) |
|---|---|
| Backend tests | `.venv\Scripts\python -m pytest -q` in `backend/` |
| Backend run | `.venv\Scripts\python -m uvicorn app.main:build --factory --host 127.0.0.1 --port 8000` |
| Admin CLI | `python -m app.cli create-user NAME`, `enroll-device "NAME"`, `list-devices`, `revoke-device ID`, `purge-events` |
| Agent tests | `.venv\Scripts\python -m pytest -q` in `windows-agent/` |
| Agent run / simulate | `python -m agent run`, `python -m agent simulate correlation`, `python -m agent check` |
| Android | open `android-app/` in Android Studio; `gradlew assembleDebug`, `gradlew test` |

## Conventions
- API prefix `/api/v1` (except `/health`); UTC ISO 8601 with `Z`; UUID ids; separate request/response schemas.
- Every rule lives in `backend/app/rules.py` with rationale, dedup window and guidance; add tests for
  benign input, exact threshold boundary, cross-device isolation and deduplication.
- Status transitions are defined once in `backend/app/services.py` (`TRANSITIONS`), mirrored in
  `android-app/.../data/Models.kt` (`Transitions`).
- Never claim a build, test or hardware run that was not actually executed. Record results in docs/PROGRESS.md.
- One milestone per commit; inspect diffs; never commit `.env`, `*.local.json`, databases or APKs.
