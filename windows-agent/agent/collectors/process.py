"""Process collector: reports processes that START after the agent's baseline.

Collected fields: process basename and PID only. No command lines, paths, usernames
or window titles are read.
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Iterable

import psutil

from ..events import make_event

log = logging.getLogger("sentinelmesh.agent")

ProcessKey = tuple[int, float]  # (pid, create_time) is unique even if a PID is reused


def _snapshot_psutil() -> dict[ProcessKey, str]:
    snapshot: dict[ProcessKey, str] = {}
    for proc in psutil.process_iter(["pid", "name", "create_time"]):
        try:
            info = proc.info
            name = info.get("name")
            if not name or info.get("create_time") is None:
                continue
            snapshot[(info["pid"], round(info["create_time"], 3))] = name
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return snapshot


class ProcessCollector:
    name = "process"

    def __init__(self, snapshot_fn: Callable[[], dict[ProcessKey, str]] = _snapshot_psutil) -> None:
        self._snapshot = snapshot_fn
        self._known: set[ProcessKey] | None = None
        self.status = "unavailable"

    def baseline(self) -> int:
        try:
            self._known = set(self._snapshot())
            self.status = "available"
        except Exception as exc:  # psutil failure: report, do not crash the agent
            log.error("Process collector unavailable: %s", exc)
            self.status = "error"
            self._known = set()
        return len(self._known)

    def poll(self) -> list[dict]:
        if self._known is None:
            self.baseline()
            return []
        try:
            current = self._snapshot()
        except Exception as exc:
            log.error("Process snapshot failed: %s", exc)
            self.status = "error"
            return []
        self.status = "available"
        new_keys: Iterable[ProcessKey] = sorted(set(current) - self._known, key=lambda k: k[1])
        events = [
            make_event("process_observed", "process_monitor", {"process_name": current[key], "pid": key[0]})
            for key in new_keys
        ]
        self._known = set(current)
        return events
