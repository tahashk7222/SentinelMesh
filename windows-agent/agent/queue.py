"""Bounded local event queue with counters and optional persistence.

Overflow policy (documented, never silent): when the queue is full the OLDEST event
is dropped, the 'dropped' counter increases, a warning is logged, and the counter is
reported to the backend in every heartbeat.
"""
from __future__ import annotations

import json
import logging
from collections import deque
from pathlib import Path
from typing import Any

log = logging.getLogger("sentinelmesh.agent")


class EventQueue:
    def __init__(self, max_events: int = 5000) -> None:
        if max_events < 1:
            raise ValueError("max_events must be at least 1")
        self.max_events = max_events
        self._items: deque[dict[str, Any]] = deque()
        self.dropped = 0          # lost because the queue was full
        self.rejected = 0         # permanently invalid, rejected by the backend
        self.sent = 0

    def __len__(self) -> int:
        return len(self._items)

    def put(self, event: dict[str, Any]) -> None:
        if len(self._items) >= self.max_events:
            self._items.popleft()
            self.dropped += 1
            log.warning("Event queue full (%d): dropped the oldest event (total dropped: %d)", self.max_events, self.dropped)
        self._items.append(event)

    def peek_batch(self, size: int) -> list[dict[str, Any]]:
        return [self._items[i] for i in range(min(size, len(self._items)))]

    def remove(self, client_event_ids: set[str]) -> None:
        self._items = deque(e for e in self._items if e["client_event_id"] not in client_event_ids)

    # ------------------------------------------------------------ persistence

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(list(self._items)), encoding="utf-8")
        tmp.replace(path)

    def load(self, path: Path) -> int:
        if not path.is_file():
            return 0
        try:
            items = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            log.warning("Could not read saved queue %s; starting empty.", path)
            return 0
        loaded = 0
        for item in items if isinstance(items, list) else []:
            if isinstance(item, dict) and "client_event_id" in item:
                self.put(item)
                loaded += 1
        path.unlink(missing_ok=True)
        return loaded
