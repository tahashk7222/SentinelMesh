from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..config import Settings
from ..database import utcnow
from ..deps import get_admin_user, get_current_user, get_db, get_settings
from ..models import Device, User
from ..security import agent_token_digest, generate_agent_token
from ..services import device_out

router = APIRouter(prefix="/devices", tags=["devices"])


@router.get("", response_model=list[schemas.DeviceOut])
def list_devices(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _user: User = Depends(get_current_user),
):
    now = utcnow()
    devices = db.scalars(select(Device).order_by(Device.enrolled_at))
    return [device_out(d, settings, now) for d in devices]


@router.post("/enroll", response_model=schemas.EnrollResponse, status_code=status.HTTP_201_CREATED)
def enroll_device(
    body: schemas.EnrollRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(get_admin_user),
):
    token = generate_agent_token()
    device = Device(display_name=body.display_name.strip(), os=body.os.strip(), agent_token_hash=agent_token_digest(token))
    db.add(device)
    db.commit()
    return schemas.EnrollResponse(device_id=device.id, display_name=device.display_name, agent_token=token)


@router.post("/{device_id}/revoke", response_model=schemas.DeviceOut)
def revoke_device(
    device_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _admin: User = Depends(get_admin_user),
):
    device = db.get(Device, device_id)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Device not found.")
    device.enabled = False
    db.commit()
    return device_out(device, settings)
