"""Request dependencies: database session, settings and authentication."""
from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings
from .models import Device, User
from .security import AGENT_TOKEN_PREFIX, RateLimiter, agent_token_digest, decode_user_token

bearer = HTTPBearer(auto_error=False)

UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Invalid or missing credentials.",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_limiter(request: Request) -> RateLimiter:
    return request.app.state.limiter


def get_db(request: Request) -> Iterator[Session]:
    db = request.app.state.session_factory()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    if credentials is None or credentials.credentials.startswith(AGENT_TOKEN_PREFIX):
        raise UNAUTHORIZED
    user_id = decode_user_token(credentials.credentials, settings.jwt_secret)
    if user_id is None:
        raise UNAUTHORIZED
    user = db.get(User, user_id)
    if user is None or not user.enabled:
        raise UNAUTHORIZED
    return user


def get_admin_user(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator role required.")
    return user


def get_current_device(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    limiter: RateLimiter = Depends(get_limiter),
) -> Device:
    """Identifies the device from its agent token. The device ID is never taken from the request body."""
    if credentials is None or not credentials.credentials.startswith(AGENT_TOKEN_PREFIX):
        raise UNAUTHORIZED
    digest = agent_token_digest(credentials.credentials)
    device = db.scalar(select(Device).where(Device.agent_token_hash == digest))
    if device is None or not device.enabled:
        raise UNAUTHORIZED
    if not limiter.allow(f"agent:{device.id}", settings.agent_rate_limit_per_minute):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Rate limit exceeded.")
    return device
