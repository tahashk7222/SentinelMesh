# Demo script (about 10 minutes)

## Before the presentation (do this 30 minutes early)

1. Phone: **Developer options → USB debugging ON**. Connect the cable and accept the "Allow USB debugging" prompt.
2. PowerShell in the project folder: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
3. Terminal 1: `.\scripts\start-backend.ps1`
4. Terminal 2: `.\scripts\start-agent.ps1` and type `YES`
5. Terminal 3: `.\scripts\connect-phone.ps1`
6. Open the SentinelMesh app on the phone and sign in.
7. Optional clean start: stop the backend, delete `backend\sentinelmesh.db`, then re-run
   `create-user.ps1` and `enroll-device.ps1` (the device needs a new token after a reset).

## 1. Explain the architecture (1 min)

"The Windows agent collects a small amount of metadata, sends it with a per-device token to a
FastAPI backend that runs on this laptop only. The backend validates events, removes duplicates,
evaluates documented rules and creates explainable incidents. The Android app is the analyst's
console." Point at the diagram in the README.

## 2. Show the endpoint is monitored (1 min)

- Agent terminal: the privacy notice, collector status (process: available, startup: available,
  security_log: unavailable) and the heartbeat lines.
- Phone → **Devices**: the laptop is **ONLINE** with its last heartbeat and collectors.

## 3. Real event → incident (2 min)

1. On the laptop, open **Notepad**.
2. Agent terminal shows `Observed process_observed notepad.exe` and `Backend raised/updated incident(s)`.
3. Phone → **Dashboard** (tap refresh): open incidents = 1, LOW = 1.
4. Tap the incident: severity, rule **DEMO-001**, evidence (process name + PID only), *Why this was
   raised*, recommended checks and the disclaimer "not proof of compromise".

## 4. Investigate and resolve (2 min)

1. Tap **Start investigating**, add a note, confirm. The status becomes INVESTIGATING.
2. Tap **Resolve**. A note is required, e.g. "I opened Notepad myself for the demo". Confirm.
3. Show the **Timeline**: system creation → Open → Investigating → Resolved, with your username.
4. Incidents tab → **History** filter shows the resolved incident.

## 5. Rules that cannot be triggered safely (2 min)

"I do not create real startup entries or fail real logins. Those rules are tested with clearly
labelled simulated events."

```powershell
.\scripts\simulate.ps1 benign-logins   # 4 failures: below the threshold, so no incident
.\scripts\simulate.ps1 correlation     # startup entry + 5 failures within 10 minutes
```

Phone: new **HIGH CORR-001**, **MEDIUM LOGIN-001** and **MEDIUM STARTUP-001** incidents, each marked
**SIMULATED**. Open CORR-001 and show its combined evidence.

## 6. Reliability and security points (1-2 min)

- **Heartbeat loss**: stop the agent (Ctrl+C) and wait about 2 minutes. The device becomes STALE and
  **DEVICE-001** ("stopped reporting", LOW) appears, explaining it is a connectivity signal, not a threat.
  Restart the agent and the timeline notes "Heartbeat resumed".
- **Duplicates**: retries reuse the same event ID, so they never create duplicate records (covered by tests).
- **Security**: tokens only in headers, agent tokens stored as digests, the backend only on 127.0.0.1,
  sensitive fields rejected. Run `.\scripts\run-tests.ps1` to show 78 passing tests.

## After the demo

`.\scripts\disconnect-phone.ps1`, then turn off USB debugging on the phone. Stop the agent and backend with Ctrl+C.
