"""Clearly labelled synthetic events for testing rules that cannot be triggered safely.

Every event has source="simulation" and is_test=true. The backend keeps them apart
from real telemetry and marks resulting incidents as SIMULATED.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .events import make_event

SCENARIOS = {
    "demo": "One simulated demo event (no rule match; checks the pipeline).",
    "process": "Simulated notepad.exe start -> DEMO-001 (simulated).",
    "startup": "Simulated new startup entry -> STARTUP-001 (simulated).",
    "login-burst": "5 simulated failed logins within 2 minutes -> LOGIN-001 (simulated).",
    "benign-logins": "4 simulated failed logins (one below threshold) -> no incident.",
    "correlation": "Startup entry + 5 failed logins within 10 minutes -> CORR-001 (simulated).",
}


def _iso(minutes_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat().replace("+00:00", "Z")


def build(scenario: str) -> list[dict]:
    def sim(event_type: str, metadata: dict, minutes_ago: float = 0) -> dict:
        return make_event(event_type, "simulation", metadata, is_test=True, observed_at=_iso(minutes_ago))

    if scenario == "demo":
        return [sim("demo_event", {"label": "pipeline-check"})]
    if scenario == "process":
        return [sim("process_observed", {"process_name": "notepad.exe", "pid": 99999})]
    if scenario == "startup":
        return [sim("startup_change", {"change": "added", "entry_name": "SimulatedUpdater", "location": "HKCU\\...\\Run"})]
    if scenario == "login-burst":
        return [sim("failed_login", {"logon_type": "interactive", "attempt": i + 1}, minutes_ago=2 - i * 0.4) for i in range(5)]
    if scenario == "benign-logins":
        return [sim("failed_login", {"logon_type": "interactive", "attempt": i + 1}, minutes_ago=2 - i * 0.4) for i in range(4)]
    if scenario == "correlation":
        events = [sim("startup_change", {"change": "added", "entry_name": "SimulatedPersistence", "location": "HKCU\\...\\Run"}, minutes_ago=6)]
        events += [sim("failed_login", {"logon_type": "interactive", "attempt": i + 1}, minutes_ago=4 - i * 0.5) for i in range(5)]
        return events
    raise ValueError(f"Unknown scenario {scenario!r}. Choose from: {', '.join(SCENARIOS)}")
