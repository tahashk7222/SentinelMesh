"""HTTP client for the backend with retry classification and exponential backoff."""
from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass, field
from typing import Any

import requests

from .queue import EventQueue

log = logging.getLogger("sentinelmesh.agent")

RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}
AUTH_STATUS = {401, 403}


@dataclass
class Backoff:
    base: float = 2.0
    maximum: float = 60.0
    failures: int = 0
    next_attempt: float = 0.0

    def ready(self, now: float | None = None) -> bool:
        return (now if now is not None else time.monotonic()) >= self.next_attempt

    def fail(self, now: float | None = None) -> float:
        self.failures += 1
        delay = min(self.maximum, self.base * (2 ** (self.failures - 1)))
        delay *= random.uniform(0.8, 1.2)  # jitter
        self.next_attempt = (now if now is not None else time.monotonic()) + delay
        return delay

    def succeed(self) -> None:
        self.failures = 0
        self.next_attempt = 0.0


@dataclass
class FlushResult:
    sent: int = 0
    duplicates: int = 0
    rejected: int = 0
    incident_ids: list[str] = field(default_factory=list)
    retry_later: bool = False
    auth_failed: bool = False


class ApiClient:
    def __init__(self, base_url: str, agent_token: str, timeout: float = 10, session: Any = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = session or requests.Session()
        # Token travels only in the Authorization header, never in a URL.
        self.headers = {"Authorization": f"Bearer {agent_token}", "Content-Type": "application/json"}

    def _post(self, path: str, payload: dict) -> requests.Response:
        return self.session.post(self.base_url + path, json=payload, headers=self.headers, timeout=self.timeout)

    def heartbeat(self, payload: dict) -> bool:
        try:
            r = self._post("/api/v1/agent/heartbeat", payload)
        except requests.RequestException as exc:
            log.warning("Heartbeat failed: %s", type(exc).__name__)
            return False
        if r.status_code in AUTH_STATUS:
            log.error("Heartbeat rejected (HTTP %d): the agent token is invalid or revoked.", r.status_code)
            return False
        return r.ok

    def send_batch(self, events: list[dict]) -> tuple[str, dict | None]:
        """Returns ("ok", body) | ("retry", None) | ("auth", None) | ("invalid", body)."""
        try:
            r = self._post("/api/v1/agent/events", {"events": events})
        except requests.RequestException as exc:
            log.warning("Backend unreachable (%s); events stay queued.", type(exc).__name__)
            return "retry", None
        if r.ok:
            return "ok", r.json()
        if r.status_code in AUTH_STATUS:
            return "auth", None
        if r.status_code in RETRYABLE_STATUS:
            return "retry", None
        try:
            body = r.json()
        except ValueError:
            body = {"detail": r.text[:200]}
        return "invalid", body


def flush(client: ApiClient, queue: EventQueue, batch_size: int) -> FlushResult:
    """Sends one batch. Invalid batches are split so one bad event cannot block good ones."""
    result = FlushResult()
    batch = queue.peek_batch(batch_size)
    if not batch:
        return result
    outcome, body = client.send_batch(batch)

    if outcome == "ok":
        for item in body.get("results", []):
            if item["status"] == "accepted":
                result.sent += 1
            else:
                result.duplicates += 1
            result.incident_ids.extend(item.get("incident_ids", []))
        queue.remove({e["client_event_id"] for e in batch})
        queue.sent += result.sent + result.duplicates
        return result

    if outcome == "auth":
        log.error("Backend rejected the agent token (401/403). Events are kept; fix the token and restart.")
        result.retry_later = result.auth_failed = True
        return result

    if outcome == "retry":
        result.retry_later = True
        return result

    # outcome == "invalid"
    if len(batch) == 1:
        log.error("Backend permanently rejected event %s: %s", batch[0]["client_event_id"], body.get("detail"))
        queue.remove({batch[0]["client_event_id"]})
        queue.rejected += 1
        result.rejected = 1
        return result
    # Retry each event on its own to isolate the invalid one(s).
    for event in batch:
        single = EventQueue(1)
        single.put(event)
        sub = flush(client, single, 1)
        if sub.retry_later:
            result.retry_later = True
            result.auth_failed = sub.auth_failed
            break
        queue.remove({event["client_event_id"]})
        result.sent += sub.sent
        result.duplicates += sub.duplicates
        result.rejected += sub.rejected
        result.incident_ids.extend(sub.incident_ids)
        queue.sent += sub.sent + sub.duplicates
        queue.rejected += sub.rejected
    return result
