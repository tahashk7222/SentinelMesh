import uuid
import warnings
from datetime import datetime, timedelta, timezone

import pytest

warnings.filterwarnings("ignore", message=".*httpx2.*")

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hash_password  # noqa: E402

PASSWORD = "Correct-Horse-42"


def make_settings(tmp_path, **overrides) -> Settings:
    values = dict(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        jwt_secret="test-secret-" + "x" * 40,
        background_tasks=False,
        login_rate_limit_per_minute=1000,
    )
    values.update(overrides)
    return Settings(**values)


@pytest.fixture
def settings(tmp_path):
    return make_settings(tmp_path)


@pytest.fixture
def app(settings):
    application = create_app(settings)
    db = application.state.session_factory()
    db.add(User(username="admin", password_hash=hash_password(PASSWORD), is_admin=True))
    db.add(User(username="viewer", password_hash=hash_password(PASSWORD), is_admin=False))
    db.commit()
    db.close()
    return application


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


def login(client, username="admin", password=PASSWORD) -> dict:
    r = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def user_headers(client):
    return login(client)


def enroll(client, headers, name="Lab-PC") -> tuple[str, dict]:
    r = client.post("/api/v1/devices/enroll", json={"display_name": name, "os": "Windows 11"}, headers=headers)
    assert r.status_code == 201, r.text
    body = r.json()
    return body["device_id"], {"Authorization": f"Bearer {body['agent_token']}"}


@pytest.fixture
def device(client, user_headers):
    return enroll(client, user_headers)


def event(event_type="process_observed", *, minutes_ago=0.0, is_test=False, source=None, client_id=None, **metadata):
    if source is None:
        source = "simulation" if is_test else {
            "process_observed": "process_monitor",
            "startup_change": "startup_monitor",
            "failed_login": "security_log",
            "demo_event": "simulation",
        }[event_type]
    observed = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    return {
        "client_event_id": client_id or str(uuid.uuid4()),
        "event_type": event_type,
        "source": source,
        "observed_at": observed.isoformat().replace("+00:00", "Z"),
        "is_test": is_test,
        "metadata": metadata,
    }


def send(client, agent_headers, *events):
    return client.post("/api/v1/agent/events", json={"events": list(events)}, headers=agent_headers)
