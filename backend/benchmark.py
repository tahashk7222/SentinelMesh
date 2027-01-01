"""Performance benchmark with a realistic amount of data.

Run from the backend folder:  .venv\\Scripts\\python benchmark.py
Uses a temporary database; your real data is not touched.
"""
from __future__ import annotations

import statistics
import tempfile
import time
import uuid
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path

warnings.filterwarnings("ignore")

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hash_password  # noqa: E402

EVENTS = 20_000
BATCH = 100
RUNS = 50


def event(kind: str, minutes_ago: float, **meta) -> dict:
    source = {"process_observed": "process_monitor", "startup_change": "startup_monitor", "failed_login": "security_log"}[kind]
    observed = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    return {"client_event_id": str(uuid.uuid4()), "event_type": kind, "source": source,
            "observed_at": observed.isoformat(), "metadata": meta}


def timed(fn, runs: int = RUNS) -> tuple[float, float]:
    samples = []
    for _ in range(runs):
        start = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - start) * 1000)
    samples.sort()
    return statistics.median(samples), samples[int(len(samples) * 0.95) - 1]


def main() -> None:
    tmp = Path(tempfile.mkdtemp())
    settings = Settings(database_url=f"sqlite:///{tmp / 'bench.db'}", jwt_secret="b" * 48, background_tasks=False,
                        agent_rate_limit_per_minute=10**9, login_rate_limit_per_minute=10**6)
    app = create_app(settings)
    db = app.state.session_factory()
    db.add(User(username="bench", password_hash=hash_password("Bench-Pass-2026")))
    db.commit()

    with TestClient(app) as c:
        user = {"Authorization": "Bearer " + c.post("/api/v1/auth/login", json={"username": "bench", "password": "Bench-Pass-2026"}).json()["access_token"]}
        agents = []
        for i in range(5):
            token = c.post("/api/v1/devices/enroll", json={"display_name": f"PC-{i}"}, headers=user).json()["agent_token"]
            agents.append({"Authorization": f"Bearer {token}"})

        # Seed: mostly ordinary processes, plus demo launches, startup changes and login bursts.
        print(f"Seeding {EVENTS:,} events across 5 devices...")
        batch_times = []
        sent = 0
        n = 0
        while sent < EVENTS:
            batch = []
            for _ in range(BATCH):
                minutes = (EVENTS - sent) * 0.05
                r = n % 100
                if r < 85:
                    batch.append(event("process_observed", minutes, process_name=f"app{n % 300}.exe", pid=n))
                elif r < 90:
                    batch.append(event("process_observed", minutes, process_name="notepad.exe", pid=n))
                elif r < 93:
                    batch.append(event("startup_change", minutes, change="added", entry_name=f"Entry{n}", location="HKCU Run"))
                else:
                    batch.append(event("failed_login", minutes, attempt=n))
                n += 1
                sent += 1
            agent = agents[(sent // BATCH) % len(agents)]
            start = time.perf_counter()
            resp = c.post("/api/v1/agent/events", json={"events": batch}, headers=agent)
            batch_times.append((time.perf_counter() - start) * 1000)
            assert resp.status_code == 200, resp.text

        incidents = c.get("/api/v1/incidents", params={"limit": 1}, headers=user).json()
        first_id = c.get("/api/v1/incidents", params={"limit": 1}, headers=user).json()["items"][0]["id"]
        print(f"Created {incidents['total']} incidents.\n")

        batch_times.sort()
        rows = [
            ("Ingest a batch of 100 events (incl. rules)", statistics.median(batch_times), batch_times[int(len(batch_times) * 0.95) - 1]),
            ("Dashboard", *timed(lambda: c.get("/api/v1/dashboard", headers=user))),
            ("Incident list (20, newest first)", *timed(lambda: c.get("/api/v1/incidents", headers=user))),
            ("Incident list filtered (HIGH, 50)", *timed(lambda: c.get("/api/v1/incidents", params={"severity": "HIGH", "limit": 50}, headers=user))),
            ("Incident detail", *timed(lambda: c.get(f"/api/v1/incidents/{first_id}", headers=user))),
            ("Devices", *timed(lambda: c.get("/api/v1/devices", headers=user))),
        ]
        print(f"{'Operation':<46}{'median ms':>10}{'p95 ms':>10}")
        for name, med, p95 in rows:
            print(f"{name:<46}{med:>10.1f}{p95:>10.1f}")


if __name__ == "__main__":
    main()
