"""Startup collector: READ-ONLY comparison of Windows 'Run' registry keys with a baseline.

Reports entry names that are added or removed. It never writes to the registry and
does not send the entry's command/path (which can contain a username).
Unavailable on non-Windows systems.
"""
from __future__ import annotations

import logging
import sys
from collections.abc import Callable

from ..events import make_event

log = logging.getLogger("sentinelmesh.agent")

RUN_KEYS = [
    ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Run"),
    ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\RunOnce"),
    ("HKLM", r"Software\Microsoft\Windows\CurrentVersion\Run"),
    ("HKLM", r"Software\Microsoft\Windows\CurrentVersion\RunOnce"),
]

Entry = tuple[str, str]  # (location, entry name)


def _read_registry() -> set[Entry]:
    import winreg  # Windows only

    hives = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}
    entries: set[Entry] = set()
    for hive_name, path in RUN_KEYS:
        location = f"{hive_name}\\...\\{path.rsplit(chr(92), 1)[-1]}"
        try:
            with winreg.OpenKey(hives[hive_name], path, 0, winreg.KEY_READ) as key:
                index = 0
                while True:
                    try:
                        name, _value, _type = winreg.EnumValue(key, index)
                    except OSError:
                        break
                    entries.add((location, name[:128] or "(default)"))
                    index += 1
        except FileNotFoundError:
            continue
        except PermissionError:
            log.info("No read access to %s (skipped).", location)
    return entries


class StartupCollector:
    name = "startup"

    def __init__(self, read_fn: Callable[[], set[Entry]] | None = None) -> None:
        self._read = read_fn or _read_registry
        self._known: set[Entry] | None = None
        self.status = "available" if (read_fn or sys.platform == "win32") else "unavailable"

    def baseline(self) -> int:
        if self.status == "unavailable":
            return 0
        try:
            self._known = self._read()
        except Exception as exc:
            log.error("Startup collector unavailable: %s", exc)
            self.status = "error"
            self._known = set()
        return len(self._known)

    def poll(self) -> list[dict]:
        if self.status == "unavailable":
            return []
        if self._known is None:
            self.baseline()
            return []
        try:
            current = self._read()
        except Exception as exc:
            log.error("Startup read failed: %s", exc)
            self.status = "error"
            return []
        self.status = "available"
        events = []
        for location, name in sorted(current - self._known):
            events.append(make_event("startup_change", "startup_monitor", {"change": "added", "entry_name": name, "location": location}))
        for location, name in sorted(self._known - current):
            events.append(make_event("startup_change", "startup_monitor", {"change": "removed", "entry_name": name, "location": location}))
        self._known = current
        return events
