"""Password hashing, user tokens, agent tokens and a small in-memory rate limiter."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()
# Used so a login for an unknown username takes as long as a wrong password.
_DUMMY_HASH = _hasher.hash("not-a-real-password-" + secrets.token_hex(8))

AGENT_TOKEN_PREFIX = "smagent_"
JWT_ALGORITHM = "HS256"


# ---------------------------------------------------------------- passwords

def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_problems(password: str) -> list[str]:
    problems = []
    if len(password) < 10:
        problems.append("at least 10 characters")
    if password.lower() == password or password.upper() == password:
        problems.append("both upper- and lower-case letters")
    if not any(c.isdigit() for c in password):
        problems.append("at least one digit")
    return problems


# ---------------------------------------------------------------- user tokens

def create_user_token(user_id: str, secret: str, expire_minutes: int) -> tuple[str, datetime]:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=expire_minutes)
    payload = {"sub": user_id, "typ": "user", "iat": int(now.timestamp()), "exp": int(expires.timestamp())}
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM), expires


def decode_user_token(token: str, secret: str) -> str | None:
    """Returns the user id, or None if the token is invalid or expired."""
    try:
        payload = jwt.decode(
            token, secret, algorithms=[JWT_ALGORITHM], options={"require": ["exp", "sub", "typ"]}
        )
    except jwt.PyJWTError:
        return None
    if payload.get("typ") != "user":
        return None
    return str(payload["sub"])


# ---------------------------------------------------------------- agent tokens

def generate_agent_token() -> str:
    # 256 bits of randomness; prefix makes leaked tokens easy to recognize.
    return AGENT_TOKEN_PREFIX + secrets.token_urlsafe(32)


def agent_token_digest(token: str) -> str:
    # The token is high-entropy random data, so a plain SHA-256 digest is sufficient
    # (no brute-force risk) and allows an indexed lookup.
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def digests_match(a: str, b: str) -> bool:
    return hmac.compare_digest(a, b)


# ---------------------------------------------------------------- rate limiting

class RateLimiter:
    """Sliding one-minute window per key. In-memory: resets when the server restarts."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit_per_minute: int, cost: int = 1) -> bool:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > 60:
                hits.popleft()
            if len(hits) + cost > limit_per_minute:
                return False
            hits.extend([now] * cost)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
