"""Business logic: ingestion, incidents, status transitions, heartbeats and retention."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import schemas
from .config import Settings
from .database import utcnow
from .models import (
    Device,
    Event,
    Incident,
    IncidentEvent,
    IncidentHistory,
    IncidentStatus,
    Severity,
)
from .rules import DISCLAIMER, RULES, Detection, evaluate_event

# Allowed status changes. Same-status updates and anything else return 409.
TRANSITIONS: dict[IncidentStatus, set[IncidentStatus]] = {
    IncidentStatus.OPEN: {IncidentStatus.INVESTIGATING, IncidentStatus.RESOLVED},
    IncidentStatus.INVESTIGATING: {IncidentStatus.RESOLVED, IncidentStatus.OPEN},
    IncidentStatus.RESOLVED: {IncidentStatus.OPEN},
}

MAX_FUTURE_SKEW = timedelta(minutes=5)


class TransitionError(Exception):
    pass


class EventRejected(Exception):
    pass


# ---------------------------------------------------------------- devices

def device_status(device: Device, settings: Settings, now: datetime | None = None) -> schemas.DeviceStatus:
    now = now or utcnow()
    if not device.enabled:
        return schemas.DeviceStatus.DISABLED
    if device.last_seen_at is None:
        return schemas.DeviceStatus.NEVER_SEEN
    age = (now - device.last_seen_at).total_seconds()
    if age <= settings.stale_after_seconds:
        return schemas.DeviceStatus.ONLINE
    if age <= settings.offline_after_seconds:
        return schemas.DeviceStatus.STALE
    return schemas.DeviceStatus.OFFLINE


def device_out(device: Device, settings: Settings, now: datetime | None = None) -> schemas.DeviceOut:
    return schemas.DeviceOut(
        id=device.id,
        display_name=device.display_name,
        os=device.os,
        enrolled_at=device.enrolled_at,
        last_seen_at=device.last_seen_at,
        enabled=device.enabled,
        status=device_status(device, settings, now),
        agent_version=device.agent_version,
        collectors=device.collectors or {},
        queue_depth=device.queue_depth,
        dropped_events=device.dropped_events,
    )


def record_heartbeat(db: Session, device: Device, body: schemas.HeartbeatRequest) -> datetime:
    now = utcnow()
    device.last_seen_at = now
    device.agent_version = body.agent_version
    device.collectors = dict(body.collectors)
    device.queue_depth = body.queue_depth
    device.dropped_events = body.dropped_events
    if device.heartbeat_alert_active:
        device.heartbeat_alert_active = False
        open_alert = db.scalar(
            select(Incident)
            .where(
                Incident.device_id == device.id,
                Incident.rule_id == "DEVICE-001",
                Incident.status != IncidentStatus.RESOLVED,
            )
            .order_by(Incident.created_at.desc())
        )
        if open_alert is not None:
            db.add(
                IncidentHistory(
                    incident_id=open_alert.id,
                    user_id=None,
                    previous_status=open_alert.status,
                    new_status=open_alert.status,
                    note=f"Heartbeat resumed at {schemas.iso_utc(now)}. Review and resolve if expected.",
                    created_at=now,
                )
            )
            open_alert.updated_at = now
    db.commit()
    return now


def check_heartbeats(db: Session, settings: Settings, now: datetime | None = None) -> list[str]:
    """DEVICE-001: raise one alert per device that missed 3 heartbeats. Returns new incident IDs."""
    now = now or utcnow()
    limit = timedelta(seconds=settings.stale_after_seconds)
    created: list[str] = []
    devices = db.scalars(
        select(Device).where(
            Device.enabled.is_(True),
            Device.last_seen_at.is_not(None),
            Device.heartbeat_alert_active.is_(False),
        )
    )
    for device in devices:
        if now - device.last_seen_at <= limit:
            continue
        missed = int((now - device.last_seen_at).total_seconds() // settings.heartbeat_interval_seconds)
        detection = Detection(
            "DEVICE-001",
            f"{device.display_name} stopped reporting",
            f"No heartbeat since {schemas.iso_utc(device.last_seen_at)} ({missed} intervals missed).",
            f"Last heartbeat was {int((now - device.last_seen_at).total_seconds())} seconds ago; "
            f"the limit is {settings.stale_after_seconds} seconds (3 missed heartbeats).",
            [],
            now,
        )
        incident = record_detection(db, device, detection, is_simulated=False, now=now)
        device.heartbeat_alert_active = True
        created.append(incident.id)
    db.commit()
    return created


# ---------------------------------------------------------------- incidents

def record_detection(
    db: Session, device: Device, detection: Detection, *, is_simulated: bool, now: datetime | None = None
) -> Incident:
    """Creates an incident, or appends evidence to a matching open one (deduplication)."""
    now = now or utcnow()
    rule = RULES[detection.rule_id]
    evidence_time = detection.evidence_time or now
    window_start = evidence_time - timedelta(minutes=rule.dedup_window_minutes)

    incident = db.scalar(
        select(Incident)
        .where(
            Incident.device_id == device.id,
            Incident.rule_id == rule.rule_id,
            Incident.is_simulated == is_simulated,
            Incident.status != IncidentStatus.RESOLVED,
            Incident.last_evidence_at >= window_start,
        )
        .order_by(Incident.created_at.desc())
    )

    if incident is None:
        incident = Incident(
            device_id=device.id,
            rule_id=rule.rule_id,
            title=detection.title[:200],
            severity=rule.severity,
            status=IncidentStatus.OPEN,
            summary=detection.summary,
            reason=detection.reason,
            guidance=list(rule.guidance),
            is_simulated=is_simulated,
            created_at=now,
            updated_at=now,
            last_evidence_at=evidence_time,
        )
        db.add(incident)
        db.flush()
        db.add(
            IncidentHistory(
                incident_id=incident.id,
                user_id=None,
                previous_status=None,
                new_status=IncidentStatus.OPEN,
                note=f"Created automatically by rule {rule.rule_id}.",
                created_at=now,
            )
        )
    else:
        incident.summary = detection.summary
        incident.reason = detection.reason
        incident.updated_at = now
        incident.last_evidence_at = max(incident.last_evidence_at, evidence_time)

    existing = set(
        db.scalars(select(IncidentEvent.event_id).where(IncidentEvent.incident_id == incident.id))
    )
    for event_id in detection.evidence_ids:
        if event_id not in existing:
            db.add(IncidentEvent(incident_id=incident.id, event_id=event_id))
            existing.add(event_id)
    db.flush()
    return incident


def ingest_events(
    db: Session, settings: Settings, device: Device, batch: schemas.EventBatch
) -> schemas.EventBatchResponse:
    """Stores a batch of events. Duplicates (same client_event_id) are acknowledged, not stored."""
    now = utcnow()
    results: list[schemas.EventResult] = []
    accepted = duplicates = 0

    for item in batch.events:
        if item.observed_at > now + MAX_FUTURE_SKEW:
            raise EventRejected(
                f"Event {item.client_event_id} has observed_at in the future; check the endpoint clock."
            )

    # One query finds every already-stored event of this batch (instead of one query per event).
    batch_ids = [str(item.client_event_id) for item in batch.events]
    known: dict[str, str] = dict(
        db.execute(
            select(Event.client_event_id, Event.id).where(
                Event.device_id == device.id, Event.client_event_id.in_(batch_ids)
            )
        ).all()
    )

    for item in batch.events:
        client_id = str(item.client_event_id)
        if client_id in known:
            duplicates += 1
            results.append(
                schemas.EventResult(client_event_id=client_id, status="duplicate", event_id=known[client_id])
            )
            continue

        savepoint = db.begin_nested()
        try:
            event = Event(
                device_id=device.id,
                client_event_id=client_id,
                event_type=item.event_type.value,
                source=item.source,
                is_test=item.is_test,
                observed_at=item.observed_at,
                received_at=now,
                metadata_json=item.metadata,
            )
            db.add(event)
            db.flush()
            incident_ids: list[str] = []
            for detection in evaluate_event(db, settings, device, event):
                incident = record_detection(db, device, detection, is_simulated=event.is_test, now=now)
                if incident.id not in incident_ids:
                    incident_ids.append(incident.id)
            savepoint.commit()
        except IntegrityError:
            # A concurrent retry stored the same client_event_id first.
            savepoint.rollback()
            existing = db.scalar(
                select(Event).where(Event.device_id == device.id, Event.client_event_id == client_id)
            )
            duplicates += 1
            results.append(
                schemas.EventResult(
                    client_event_id=client_id, status="duplicate", event_id=existing.id if existing else ""
                )
            )
            continue

        accepted += 1
        known[client_id] = event.id  # a repeat later in the same batch is a duplicate
        results.append(
            schemas.EventResult(
                client_event_id=client_id, status="accepted", event_id=event.id, incident_ids=incident_ids
            )
        )

    device.last_seen_at = now
    db.commit()
    return schemas.EventBatchResponse(accepted=accepted, duplicates=duplicates, results=results)


def _evidence_counts(db: Session, incident_ids: list[str]) -> dict[str, int]:
    if not incident_ids:
        return {}
    rows = db.execute(
        select(IncidentEvent.incident_id, func.count())
        .where(IncidentEvent.incident_id.in_(incident_ids))
        .group_by(IncidentEvent.incident_id)
    )
    return {incident_id: count for incident_id, count in rows}


def incident_summaries(db: Session, incidents: list[Incident]) -> list[schemas.IncidentSummary]:
    counts = _evidence_counts(db, [i.id for i in incidents])
    return [
        schemas.IncidentSummary(
            id=i.id,
            device_id=i.device_id,
            device_name=i.device.display_name,
            rule_id=i.rule_id,
            title=i.title,
            severity=i.severity,
            status=i.status,
            summary=i.summary,
            is_simulated=i.is_simulated,
            evidence_count=counts.get(i.id, 0),
            created_at=i.created_at,
            updated_at=i.updated_at,
            resolved_at=i.resolved_at,
        )
        for i in incidents
    ]


def list_incidents(
    db: Session,
    status: IncidentStatus | None,
    severity: Severity | None,
    limit: int,
    offset: int,
) -> schemas.IncidentPage:
    query = select(Incident)
    count_query = select(func.count()).select_from(Incident)
    if status is not None:
        query = query.where(Incident.status == status)
        count_query = count_query.where(Incident.status == status)
    if severity is not None:
        query = query.where(Incident.severity == severity)
        count_query = count_query.where(Incident.severity == severity)
    query = query.order_by(Incident.created_at.desc(), Incident.id.desc()).limit(limit).offset(offset)
    incidents = list(db.scalars(query))
    return schemas.IncidentPage(
        items=incident_summaries(db, incidents),
        total=db.scalar(count_query) or 0,
        limit=limit,
        offset=offset,
    )


def incident_detail(db: Session, incident: Incident) -> schemas.IncidentDetail:
    summary = incident_summaries(db, [incident])[0]
    evidence = list(
        db.scalars(
            select(Event)
            .join(IncidentEvent, IncidentEvent.event_id == Event.id)
            .where(IncidentEvent.incident_id == incident.id)
            .order_by(Event.observed_at, Event.id)
        )
    )
    history = list(
        db.scalars(
            select(IncidentHistory)
            .where(IncidentHistory.incident_id == incident.id)
            .order_by(IncidentHistory.created_at, IncidentHistory.id)
        )
    )
    rule = RULES[incident.rule_id]
    return schemas.IncidentDetail(
        **summary.model_dump(),
        reason=incident.reason,
        explanation=schemas.Explanation(
            rule_id=rule.rule_id,
            rule_name=rule.name,
            reason=incident.reason,
            threshold_rationale=rule.threshold_rationale,
            guidance=list(incident.guidance),
            disclaimer=DISCLAIMER,
        ),
        evidence=[schemas.EventOut.model_validate(e) for e in evidence],
        history=[
            schemas.HistoryOut(
                id=h.id,
                previous_status=h.previous_status,
                new_status=h.new_status,
                note=h.note,
                username=h.user.username if h.user else None,
                created_at=h.created_at,
            )
            for h in history
        ],
    )


def change_status(
    db: Session, incident: Incident, new_status: IncidentStatus, note: str, user_id: str
) -> Incident:
    """Validates the transition and appends history in the same transaction."""
    current = incident.status
    if new_status not in TRANSITIONS[current]:
        raise TransitionError(f"Cannot change status from {current.value} to {new_status.value}.")
    now = utcnow()
    incident.status = new_status
    incident.updated_at = now
    incident.resolved_at = now if new_status == IncidentStatus.RESOLVED else None
    db.add(
        IncidentHistory(
            incident_id=incident.id,
            user_id=user_id,
            previous_status=current,
            new_status=new_status,
            note=note.strip(),
            created_at=now,
        )
    )
    db.commit()
    return incident


# ---------------------------------------------------------------- dashboard

def dashboard(db: Session, settings: Settings) -> schemas.DashboardOut:
    now = utcnow()
    devices = list(db.scalars(select(Device).where(Device.enabled.is_(True))))
    statuses = [device_status(d, settings, now) for d in devices]

    by_status = {s.value: 0 for s in IncidentStatus}
    for status, count in db.execute(select(Incident.status, func.count()).group_by(Incident.status)):
        by_status[status.value] = count

    open_by_severity = {s.value: 0 for s in Severity}
    for severity, count in db.execute(
        select(Incident.severity, func.count())
        .where(Incident.status != IncidentStatus.RESOLVED)
        .group_by(Incident.severity)
    ):
        open_by_severity[severity.value] = count

    recent = list(db.scalars(select(Incident).order_by(Incident.created_at.desc(), Incident.id.desc()).limit(5)))
    return schemas.DashboardOut(
        devices_total=len(devices),
        devices_online=statuses.count(schemas.DeviceStatus.ONLINE),
        devices_stale=statuses.count(schemas.DeviceStatus.STALE),
        devices_offline=statuses.count(schemas.DeviceStatus.OFFLINE) + statuses.count(schemas.DeviceStatus.NEVER_SEEN),
        open_incidents=by_status["OPEN"] + by_status["INVESTIGATING"],
        incidents_by_status=by_status,
        open_by_severity=open_by_severity,
        events_last_24h=db.scalar(
            select(func.count()).select_from(Event).where(Event.received_at >= now - timedelta(hours=24))
        )
        or 0,
        recent_incidents=incident_summaries(db, recent),
        generated_at=now,
    )


# ---------------------------------------------------------------- retention

def purge_old_events(db: Session, settings: Settings, now: datetime | None = None) -> int:
    """Deletes events older than the retention period that are NOT evidence for any incident."""
    now = now or utcnow()
    cutoff = now - timedelta(days=settings.retention_days)
    referenced = exists().where(IncidentEvent.event_id == Event.id)
    old_ids = list(db.scalars(select(Event.id).where(Event.received_at < cutoff, ~referenced)))
    for start in range(0, len(old_ids), 500):
        chunk = old_ids[start:start + 500]
        db.query(Event).filter(Event.id.in_(chunk)).delete(synchronize_session=False)
    db.commit()
    return len(old_ids)
