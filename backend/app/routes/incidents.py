from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import schemas
from ..config import Settings
from ..deps import get_current_user, get_db, get_settings
from ..models import Event, Incident, IncidentStatus, Severity, User
from ..rules import RULES
from ..services import TransitionError, change_status, dashboard, incident_detail, list_incidents

router = APIRouter(tags=["incidents"])


@router.get("/incidents", response_model=schemas.IncidentPage)
def get_incidents(
    status_filter: IncidentStatus | None = Query(default=None, alias="status"),
    severity: Severity | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100_000),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return list_incidents(db, status_filter, severity, limit, offset)


@router.get("/incidents/{incident_id}", response_model=schemas.IncidentDetail)
def get_incident(incident_id: str, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Incident not found.")
    return incident_detail(db, incident)


# PATCH is the REST verb; POST is accepted too because some Android HTTP stacks refuse PATCH.
@router.api_route("/incidents/{incident_id}/status", methods=["PATCH", "POST"], response_model=schemas.IncidentDetail)
def update_status(
    incident_id: str,
    body: schemas.StatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not user.is_admin:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "View-only accounts can review incidents but cannot change their status."
        )
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Incident not found.")
    try:
        change_status(db, incident, body.status, body.note, user.id)
    except TransitionError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return incident_detail(db, incident)


@router.get("/dashboard", response_model=schemas.DashboardOut)
def get_dashboard(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _user: User = Depends(get_current_user),
):
    return dashboard(db, settings)


@router.get("/events", response_model=schemas.EventPage)
def get_events(
    device_id: str | None = Query(default=None, max_length=36),
    event_type: str | None = Query(default=None, max_length=32),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0, le=100_000),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    query = select(Event)
    count = select(func.count()).select_from(Event)
    if device_id:
        query, count = query.where(Event.device_id == device_id), count.where(Event.device_id == device_id)
    if event_type:
        query, count = query.where(Event.event_type == event_type), count.where(Event.event_type == event_type)
    rows = db.scalars(query.order_by(Event.observed_at.desc(), Event.id.desc()).limit(limit).offset(offset))
    return schemas.EventPage(
        items=[schemas.EventOut.model_validate(e) for e in rows],
        total=db.scalar(count) or 0,
        limit=limit,
        offset=offset,
    )


@router.get("/rules", response_model=list[schemas.RuleOut])
def get_rules(_user: User = Depends(get_current_user)):
    return [
        schemas.RuleOut(
            rule_id=r.rule_id,
            name=r.name,
            severity=r.severity,
            description=r.description,
            threshold_rationale=r.threshold_rationale,
            dedup_window_minutes=r.dedup_window_minutes,
        )
        for r in RULES.values()
    ]
