"""Settings loaded from environment variables (and an optional backend/.env file)."""
from __future__ import annotations

import logging
import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger("sentinelmesh")

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Minimal .env reader: KEY=VALUE lines, '#' comments. Real env vars win."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def _int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return int(value)


@dataclass
class Settings:
    database_url: str = "sqlite:///./sentinelmesh.db"
    jwt_secret: str = ""
    token_expire_minutes: int = 120
    heartbeat_interval_seconds: int = 30
    stale_after_seconds: int = 90
    offline_after_seconds: int = 600
    demo_process_names: list[str] = field(default_factory=lambda: ["notepad.exe"])
    retention_days: int = 30
    max_batch_size: int = 100
    agent_rate_limit_per_minute: int = 600
    login_rate_limit_per_minute: int = 10
    background_tasks: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        _load_dotenv(BACKEND_DIR / ".env")
        secret = os.environ.get("SM_JWT_SECRET", "")
        if not secret or secret == "change-me":
            # Never fall back to a public default secret. A random one is safe but
            # means every login expires when the server restarts.
            secret = secrets.token_urlsafe(48)
            log.warning(
                "SM_JWT_SECRET is not set: using a temporary random secret. "
                "Run scripts/setup-backend.ps1 or set it in backend/.env."
            )
        url = os.environ.get("SM_DATABASE_URL", cls.database_url)
        # Make relative SQLite paths relative to the backend folder, not the shell.
        if url.startswith("sqlite:///./"):
            url = "sqlite:///" + str(BACKEND_DIR / url[len("sqlite:///./"):])
        names = os.environ.get("SM_DEMO_PROCESS_NAMES", "notepad.exe")
        return cls(
            database_url=url,
            jwt_secret=secret,
            token_expire_minutes=_int("SM_TOKEN_EXPIRE_MINUTES", 120),
            heartbeat_interval_seconds=_int("SM_HEARTBEAT_INTERVAL_SECONDS", 30),
            stale_after_seconds=_int("SM_STALE_AFTER_SECONDS", 90),
            offline_after_seconds=_int("SM_OFFLINE_AFTER_SECONDS", 600),
            demo_process_names=[n.strip().lower() for n in names.split(",") if n.strip()],
            retention_days=_int("SM_RETENTION_DAYS", 30),
            max_batch_size=_int("SM_MAX_BATCH_SIZE", 100),
            agent_rate_limit_per_minute=_int("SM_AGENT_RATE_LIMIT_PER_MINUTE", 600),
            login_rate_limit_per_minute=_int("SM_LOGIN_RATE_LIMIT_PER_MINUTE", 10),
        )
