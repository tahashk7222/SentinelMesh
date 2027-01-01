"""Agent configuration: agent.local.json (git-ignored) plus environment overrides."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

AGENT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = AGENT_DIR / "agent.local.json"
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


class ConfigError(Exception):
    pass


@dataclass
class AgentConfig:
    backend_url: str = "http://127.0.0.1:8000"
    agent_token: str = ""
    process_poll_seconds: float = 5
    startup_poll_seconds: float = 30
    heartbeat_seconds: float = 30
    batch_size: int = 50
    queue_max_events: int = 5000
    request_timeout_seconds: float = 10
    queue_file: str = "queue/pending.json"

    @property
    def queue_path(self) -> Path:
        path = Path(self.queue_file)
        return path if path.is_absolute() else AGENT_DIR / path

    def validate(self) -> None:
        if not self.agent_token or not self.agent_token.startswith("smagent_"):
            raise ConfigError(
                "No valid agent token. Run 'python -m app.cli enroll-device' in the backend and put the "
                "token in windows-agent/agent.local.json (or set SM_AGENT_TOKEN)."
            )
        url = urlparse(self.backend_url)
        if url.scheme not in ("http", "https") or not url.hostname:
            raise ConfigError(f"backend_url must look like http://127.0.0.1:8000, got {self.backend_url!r}")
        if url.scheme == "http" and url.hostname not in LOOPBACK_HOSTS:
            # Never send the agent token or telemetry in cleartext over a real network.
            raise ConfigError("Plain http is only allowed to a loopback address. Use https for other hosts.")
        if not (1 <= self.batch_size <= 100):
            raise ConfigError("batch_size must be between 1 and 100.")
        if self.process_poll_seconds < 1 or self.heartbeat_seconds < 5:
            raise ConfigError("Polling too fast: process_poll_seconds >= 1 and heartbeat_seconds >= 5.")


def load_config(path: Path | None = None) -> AgentConfig:
    path = path or DEFAULT_CONFIG
    values: dict = {}
    if path.is_file():
        try:
            values = json.loads(path.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as exc:
            raise ConfigError(f"{path.name} is not valid JSON: {exc}") from exc
    known = AgentConfig.__dataclass_fields__.keys()
    unknown = set(values) - set(known)
    if unknown:
        raise ConfigError(f"Unknown setting(s) in {path.name}: {', '.join(sorted(unknown))}")
    config = AgentConfig(**values)
    if os.environ.get("SM_AGENT_TOKEN"):
        config.agent_token = os.environ["SM_AGENT_TOKEN"]
    if os.environ.get("SM_BACKEND_URL"):
        config.backend_url = os.environ["SM_BACKEND_URL"]
    config.backend_url = config.backend_url.rstrip("/")
    return config
