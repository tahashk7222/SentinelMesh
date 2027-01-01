"""Detection rules.

Every rule is explicit and explainable: it states what it matched, why, and what a
person should check next. A detection is an indicator for review, never proof of a
compromise. Simulated (is_test) events are only ever compared with other simulated
events, so test data can never raise or inflate a real incident.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings
from .models import Device, Event, Severity

DISCLAIMER = (
    "This incident is an indicator for review based on a documented rule. "
    "It is not proof that the device is compromised."
)


@dataclass(frozen=True)
class RuleDef:
    rule_id: str
    name: str
    severity: Severity
    description: str
    threshold_rationale: str
    dedup_window_minutes: int
    guidance: tuple[str, ...]


RULES: dict[str, RuleDef] = {
    r.rule_id: r
    for r in [
        RuleDef(
            "DEMO-001",
            "Demonstration process observed",
            Severity.LOW,
            "A configured harmless demonstration process (default: notepad.exe) started on the "
            "endpoint. Demonstration-only rule that proves the real event-to-incident pipeline.",
            "Matches a single event. Repeat launches within 10 minutes are grouped into the same "
            "incident so the demo does not flood the app.",
            10,
            (
                "Confirm that you launched the demonstration process yourself.",
                "Resolve the incident with a note once the demo is confirmed.",
            ),
        ),
        RuleDef(
            "STARTUP-001",
            "New startup entry observed",
            Severity.MEDIUM,
            "A new program was added to a Windows startup location compared with the agent's "
            "baseline. Legitimate software does this often; it is a review indicator.",
            "Any addition relative to the baseline is reported; changes within 60 minutes are "
            "grouped because installers often add several entries at once.",
            60,
            (
                "Check whether you or an installer recently added this program.",
                "Look up the entry name and confirm the publisher is expected.",
                "If unexpected, review it in Task Manager > Startup apps. Do not delete files blindly.",
            ),
        ),
        RuleDef(
            "LOGIN-001",
            "Repeated failed logins",
            Severity.MEDIUM,
            "At least 5 failed login events were recorded for the same endpoint within 5 minutes.",
            "5 failures in 5 minutes is above normal typing mistakes but low enough to notice "
            "password guessing early. Exactly 5 events inside the window triggers the rule; 4 do not.",
            15,
            (
                "Ask the device owner whether they mistyped their password.",
                "Check whether the failures continue after this alert.",
                "If they are unexplained, change the account password and review sign-in activity.",
            ),
        ),
        RuleDef(
            "DEVICE-001",
            "Endpoint stopped reporting",
            Severity.LOW,
            "A registered endpoint missed 3 consecutive heartbeats (default 90 seconds). This "
            "usually means the agent was stopped, the computer slept, or the network dropped.",
            "3 missed intervals avoids alerting on a single delayed heartbeat. Only one alert is "
            "raised until the endpoint reports again.",
            24 * 60,
            (
                "Check whether the computer is on, awake and connected.",
                "Check whether the agent terminal window is still running.",
                "This is a connectivity signal, not a security threat by itself.",
            ),
        ),
        RuleDef(
            "CORR-001",
            "Startup change combined with failed logins",
            Severity.HIGH,
            "A new startup entry and at least 5 failed logins were observed on the same endpoint "
            "within 10 minutes. Together these deserve priority review.",
            "10 minutes links activity that plausibly belongs to one session while keeping "
            "unrelated events apart. HIGH means review priority, not confirmed compromise.",
            30,
            (
                "Review the related LOGIN-001 and STARTUP-001 evidence together.",
                "Confirm with the device owner whether they installed software and mistyped passwords.",
                "If unexplained, disconnect the device from the network and ask an administrator to review it.",
            ),
        ),
    ]
}

LOGIN_THRESHOLD = 5
LOGIN_WINDOW = timedelta(minutes=5)
CORR_WINDOW = timedelta(minutes=10)


@dataclass
class Detection:
    rule_id: str
    title: str
    summary: str
    reason: str
    evidence_ids: list[str] = field(default_factory=list)
    evidence_time: datetime | None = None


def _window_events(
    db: Session, event: Event, event_type: str, start: datetime, end: datetime
) -> list[Event]:
    stmt = (
        select(Event)
        .where(
            Event.device_id == event.device_id,
            Event.is_test == event.is_test,
            Event.event_type == event_type,
            Event.observed_at >= start,
            Event.observed_at <= end,
        )
        .order_by(Event.observed_at, Event.id)
        .limit(200)
    )
    return list(db.scalars(stmt))


def _is_startup_added(event: Event) -> bool:
    return event.event_type == "startup_change" and str(event.metadata_json.get("change", "")).lower() == "added"


def evaluate_event(db: Session, settings: Settings, device: Device, event: Event) -> list[Detection]:
    """Runs every event-based rule against a newly stored event."""
    detections: list[Detection] = []
    meta = event.metadata_json or {}

    # DEMO-001
    if event.event_type == "process_observed":
        name = str(meta.get("process_name", "")).lower()
        if name and name in settings.demo_process_names:
            detections.append(
                Detection(
                    "DEMO-001",
                    f"Demo process {name} started on {device.display_name}",
                    f"{name} was observed starting (PID {meta.get('pid', 'unknown')}).",
                    f"Process name '{name}' is in the configured demonstration list.",
                    [event.id],
                    event.observed_at,
                )
            )

    # STARTUP-001
    if _is_startup_added(event):
        entry = meta.get("entry_name", "unknown entry")
        location = meta.get("location", "a startup location")
        detections.append(
            Detection(
                "STARTUP-001",
                f"New startup entry '{entry}' on {device.display_name}",
                f"Startup entry '{entry}' was added in {location}.",
                "The entry was not present in the agent's baseline of startup programs.",
                [event.id],
                event.observed_at,
            )
        )

    # LOGIN-001
    if event.event_type == "failed_login":
        failures = _window_events(db, event, "failed_login", event.observed_at - LOGIN_WINDOW, event.observed_at)
        if len(failures) >= LOGIN_THRESHOLD:
            detections.append(
                Detection(
                    "LOGIN-001",
                    f"Repeated failed logins on {device.display_name}",
                    f"{len(failures)} failed logins within 5 minutes.",
                    f"{len(failures)} failed login events in the 5 minutes up to "
                    f"{event.observed_at.isoformat()} (threshold {LOGIN_THRESHOLD}).",
                    [e.id for e in failures],
                    event.observed_at,
                )
            )

    # CORR-001 (checked whenever one of its two ingredients arrives)
    if event.event_type == "failed_login" or _is_startup_added(event):
        start = event.observed_at - CORR_WINDOW
        startups = [e for e in _window_events(db, event, "startup_change", start, event.observed_at) if _is_startup_added(e)]
        failures = _window_events(db, event, "failed_login", start, event.observed_at)
        if startups and len(failures) >= LOGIN_THRESHOLD:
            detections.append(
                Detection(
                    "CORR-001",
                    f"Startup change and failed logins on {device.display_name}",
                    f"{len(startups)} new startup entr{'y' if len(startups) == 1 else 'ies'} and "
                    f"{len(failures)} failed logins within 10 minutes.",
                    "Both a startup addition and repeated failed logins occurred on the same endpoint "
                    "within the 10-minute correlation window.",
                    [e.id for e in startups + failures],
                    event.observed_at,
                )
            )

    return detections
