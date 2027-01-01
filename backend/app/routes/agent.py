from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import schemas
from ..config import Settings
from ..deps import get_current_device, get_db, get_settings
from ..models import Device
from ..services import EventRejected, ingest_events, record_heartbeat

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/heartbeat", response_model=schemas.HeartbeatResponse)
def heartbeat(
    body: schemas.HeartbeatRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    device: Device = Depends(get_current_device),
):
    received = record_heartbeat(db, device, body)
    return schemas.HeartbeatResponse(
        device_id=device.id, received_at=received, heartbeat_interval_seconds=settings.heartbeat_interval_seconds
    )


@router.post("/events", response_model=schemas.EventBatchResponse)
def post_events(
    batch: schemas.EventBatch,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    device: Device = Depends(get_current_device),
):
    if len(batch.events) > settings.max_batch_size:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"A batch may contain at most {settings.max_batch_size} events.",
        )
    try:
        return ingest_events(db, settings, device, batch)
    except EventRejected as exc:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
