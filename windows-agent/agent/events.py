"""Event envelope. Only the fields each rule needs are collected."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

# Defence in depth: the agent refuses to send these even if a collector produced them.
FORBIDDEN_KEYS = {
    "password", "passwd", "secret", "token", "cmdline", "command_line", "commandline",
    "username", "user", "keystrokes", "content", "file_content", "url", "history", "email",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def make_event(
    event_type: str, source: str, metadata: dict[str, Any], *, is_test: bool = False, observed_at: str | None = None
) -> dict[str, Any]:
    """Builds an event with a stable client_event_id (kept unchanged across retries)."""
    bad = FORBIDDEN_KEYS.intersection(k.lower() for k in metadata)
    if bad:
        raise ValueError(f"Refusing to collect sensitive field(s): {', '.join(sorted(bad))}")
    return {
        "client_event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "source": source,
        "observed_at": observed_at or utc_now_iso(),
        "is_test": is_test,
        "metadata": metadata,
    }
