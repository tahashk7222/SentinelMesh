"""Request and response schemas (separate models for input and output)."""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator, model_validator

from .models import IncidentStatus, Severity

# Keys that must never appear in telemetry: the agent collects metadata only.
FORBIDDEN_METADATA_KEYS = {
    "password", "passwd", "secret", "token", "cmdline", "command_line", "commandline",
    "username", "user", "keystrokes", "content", "file_content", "url", "history", "email",
}
MAX_METADATA_BYTES = 4096
MAX_METADATA_KEYS = 20
MAX_STRING = 256
SOURCE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,31}$")


def iso_utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class OutModel(BaseModel):
    """Base for responses: datetimes are always serialized as ISO 8601 UTC with 'Z'."""

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("*", when_used="json", check_fields=False)
    def _ser(self, value: Any):
        if isinstance(value, datetime):
            return iso_utc(value)
        return value


class InModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- auth

class LoginRequest(InModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class TokenResponse(OutModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    username: str
    is_admin: bool


class UserOut(OutModel):
    id: str
    username: str
    is_admin: bool


# ---------------------------------------------------------------- devices

class DeviceStatus(str, Enum):
    NEVER_SEEN = "NEVER_SEEN"
    ONLINE = "ONLINE"
    STALE = "STALE"
    OFFLINE = "OFFLINE"
    DISABLED = "DISABLED"


class EnrollRequest(InModel):
    display_name: str = Field(min_length=1, max_length=100)
    os: str = Field(default="Windows", min_length=1, max_length=100)


class EnrollResponse(OutModel):
    device_id: str
    display_name: str
    agent_token: str
    note: str = "Store this agent token now. It is shown only once."


class DeviceOut(OutModel):
    id: str
    display_name: str
    os: str
    enrolled_at: datetime
    last_seen_at: datetime | None
    enabled: bool
    status: DeviceStatus
    agent_version: str | None
    collectors: dict[str, str]
    queue_depth: int
    dropped_events: int


# ---------------------------------------------------------------- agent

class HeartbeatRequest(InModel):
    agent_version: str = Field(default="unknown", max_length=32)
    collectors: dict[str, str] = Field(default_factory=dict)
    queue_depth: int = Field(default=0, ge=0, le=1_000_000)
    dropped_events: int = Field(default=0, ge=0, le=1_000_000_000)

    @field_validator("collectors")
    @classmethod
    def _collectors(cls, value: dict[str, str]):
        if len(value) > 10:
            raise ValueError("At most 10 collectors may be reported.")
        allowed = {"available", "unavailable", "disabled", "error"}
        for name, state in value.items():
            if not SOURCE_PATTERN.match(name):
                raise ValueError(f"Invalid collector name: {name!r}")
            if state not in allowed:
                raise ValueError(f"Collector state must be one of {sorted(allowed)}")
        return value


class HeartbeatResponse(OutModel):
    device_id: str
    received_at: datetime
    heartbeat_interval_seconds: int


class EventType(str, Enum):
    PROCESS_OBSERVED = "process_observed"
    STARTUP_CHANGE = "startup_change"
    FAILED_LOGIN = "failed_login"
    DEMO_EVENT = "demo_event"


def _check_metadata(value: Any, depth: int = 0) -> None:
    if depth > 2:
        raise ValueError("Metadata may be nested at most 2 levels deep.")
    if isinstance(value, dict):
        if len(value) > MAX_METADATA_KEYS:
            raise ValueError(f"Metadata objects may have at most {MAX_METADATA_KEYS} keys.")
        for key, item in value.items():
            if not isinstance(key, str) or not (1 <= len(key) <= 64):
                raise ValueError("Metadata keys must be strings of 1-64 characters.")
            if key.lower() in FORBIDDEN_METADATA_KEYS:
                raise ValueError(f"Metadata key {key!r} is not allowed (sensitive data).")
            _check_metadata(item, depth + 1)
    elif isinstance(value, list):
        if len(value) > 50:
            raise ValueError("Metadata lists may have at most 50 items.")
        for item in value:
            _check_metadata(item, depth + 1)
    elif isinstance(value, str):
        if len(value) > MAX_STRING:
            raise ValueError(f"Metadata strings may be at most {MAX_STRING} characters.")
    elif value is None or isinstance(value, (bool, int, float)):
        return
    else:
        raise ValueError("Unsupported metadata value type.")


class EventIn(InModel):
    client_event_id: uuid.UUID
    event_type: EventType
    source: str = Field(min_length=2, max_length=32)
    observed_at: datetime
    is_test: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("source")
    @classmethod
    def _source(cls, value: str):
        if not SOURCE_PATTERN.match(value):
            raise ValueError("source must be lowercase letters, digits or '_' (2-32 chars).")
        return value

    @field_validator("observed_at")
    @classmethod
    def _observed_at(cls, value: datetime):
        if value.tzinfo is None:
            raise ValueError("observed_at must include a timezone (use UTC, e.g. 2026-12-25T10:00:00Z).")
        return value.astimezone(timezone.utc)

    @field_validator("metadata")
    @classmethod
    def _metadata(cls, value: dict[str, Any]):
        _check_metadata(value)
        if len(json.dumps(value, separators=(",", ":"))) > MAX_METADATA_BYTES:
            raise ValueError(f"Metadata may be at most {MAX_METADATA_BYTES} bytes.")
        return value

    @model_validator(mode="after")
    def _simulation_is_labelled(self):
        if self.source == "simulation" and not self.is_test:
            raise ValueError("Events with source='simulation' must set is_test=true.")
        if self.event_type == EventType.DEMO_EVENT and not self.is_test:
            raise ValueError("demo_event events must set is_test=true.")
        return self


class EventBatch(InModel):
    events: list[EventIn] = Field(min_length=1)


class EventResult(OutModel):
    client_event_id: str
    status: str  # "accepted" | "duplicate"
    event_id: str
    incident_ids: list[str] = Field(default_factory=list)


class EventBatchResponse(OutModel):
    accepted: int
    duplicates: int
    results: list[EventResult]


class EventOut(OutModel):
    id: str
    device_id: str
    client_event_id: str
    event_type: str
    source: str
    is_test: bool
    observed_at: datetime
    received_at: datetime
    metadata: dict[str, Any] = Field(validation_alias="metadata_json")


class EventPage(OutModel):
    items: list[EventOut]
    total: int
    limit: int
    offset: int


# ---------------------------------------------------------------- incidents

class IncidentSummary(OutModel):
    id: str
    device_id: str
    device_name: str
    rule_id: str
    title: str
    severity: Severity
    status: IncidentStatus
    summary: str
    is_simulated: bool
    evidence_count: int
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None


class IncidentPage(OutModel):
    items: list[IncidentSummary]
    total: int
    limit: int
    offset: int


class HistoryOut(OutModel):
    id: str
    previous_status: IncidentStatus | None
    new_status: IncidentStatus
    note: str
    username: str | None
    created_at: datetime


class Explanation(OutModel):
    rule_id: str
    rule_name: str
    reason: str
    threshold_rationale: str
    guidance: list[str]
    disclaimer: str


class IncidentDetail(IncidentSummary):
    reason: str
    explanation: Explanation
    evidence: list[EventOut]
    history: list[HistoryOut]


class StatusUpdate(InModel):
    status: IncidentStatus
    note: str = Field(default="", max_length=1000)


# ---------------------------------------------------------------- dashboard / rules

class DashboardOut(OutModel):
    devices_total: int
    devices_online: int
    devices_stale: int
    devices_offline: int
    open_incidents: int
    incidents_by_status: dict[str, int]
    open_by_severity: dict[str, int]
    events_last_24h: int
    recent_incidents: list[IncidentSummary]
    generated_at: datetime


class RuleOut(OutModel):
    rule_id: str
    name: str
    severity: Severity
    description: str
    threshold_rationale: str
    dedup_window_minutes: int
