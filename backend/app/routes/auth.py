from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..config import Settings
from ..deps import get_current_user, get_db, get_limiter, get_settings
from ..models import User
from ..security import RateLimiter, create_user_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=schemas.TokenResponse)
def login(
    body: schemas.LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    limiter: RateLimiter = Depends(get_limiter),
):
    client = request.client.host if request.client else "unknown"
    if not limiter.allow(f"login:{client}:{body.username.lower()}", settings.login_rate_limit_per_minute):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many login attempts. Wait a minute.")
    user = db.scalar(select(User).where(User.username == body.username))
    valid = verify_password(body.password, user.password_hash if user else None)
    if not valid or user is None or not user.enabled:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid username or password.")
    token, expires = create_user_token(user.id, settings.jwt_secret, settings.token_expire_minutes)
    return schemas.TokenResponse(
        access_token=token, expires_at=expires, username=user.username, is_admin=user.is_admin
    )


@router.get("/me", response_model=schemas.UserOut)
def me(user: User = Depends(get_current_user)):
    return user
