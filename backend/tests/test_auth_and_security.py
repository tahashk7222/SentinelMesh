from datetime import datetime, timedelta, timezone

import jwt

from app.security import JWT_ALGORITHM
from tests.conftest import PASSWORD, enroll, event, login, send


def test_health_is_public_and_minimal(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "version": r.json()["version"]}


def test_valid_login_returns_expiring_token(client):
    r = client.post("/api/v1/auth/login", json={"username": "admin", "password": PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["access_token"]
    assert body["expires_at"].endswith("Z")


def test_wrong_password_and_unknown_user_return_401(client):
    assert client.post("/api/v1/auth/login", json={"username": "admin", "password": "nope"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": "ghost", "password": PASSWORD}).status_code == 401


def test_login_rate_limit(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.conftest import make_settings

    app = create_app(make_settings(tmp_path, login_rate_limit_per_minute=3))
    with TestClient(app) as c:
        codes = [c.post("/api/v1/auth/login", json={"username": "x", "password": "y"}).status_code for _ in range(4)]
    assert codes == [401, 401, 401, 429]


def test_protected_routes_reject_missing_and_invalid_tokens(client):
    for path in ["/api/v1/incidents", "/api/v1/devices", "/api/v1/dashboard", "/api/v1/events", "/api/v1/rules"]:
        assert client.get(path).status_code == 401
        assert client.get(path, headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_expired_user_token_is_rejected(client, settings, app):
    db = app.state.session_factory()
    from app.models import User

    user = db.query(User).filter_by(username="admin").one()
    past = datetime.now(timezone.utc) - timedelta(hours=1)
    token = jwt.encode(
        {"sub": user.id, "typ": "user", "iat": int(past.timestamp()), "exp": int(past.timestamp()) + 60},
        settings.jwt_secret,
        algorithm=JWT_ALGORITHM,
    )
    assert client.get("/api/v1/incidents", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_token_signed_with_other_secret_is_rejected(client, app):
    db = app.state.session_factory()
    from app.models import User

    user = db.query(User).filter_by(username="admin").one()
    token = jwt.encode({"sub": user.id, "typ": "user", "exp": 9999999999}, "attacker-secret-that-is-long-enough-1234567890", algorithm="HS256")
    assert client.get("/api/v1/incidents", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_disabled_user_token_stops_working(client, app, user_headers):
    db = app.state.session_factory()
    from app.models import User

    db.query(User).filter_by(username="admin").update({"enabled": False})
    db.commit()
    assert client.get("/api/v1/incidents", headers=user_headers).status_code == 401


def test_enrollment_requires_admin(client):
    viewer = login(client, "viewer")
    r = client.post("/api/v1/devices/enroll", json={"display_name": "X"}, headers=viewer)
    assert r.status_code == 403


def test_agent_token_shown_once_and_never_listed(client, user_headers):
    device_id, agent = enroll(client, user_headers)
    token = agent["Authorization"].split()[1]
    assert token.startswith("smagent_") and len(token) > 40
    listing = client.get("/api/v1/devices", headers=user_headers)
    assert listing.status_code == 200
    assert token not in listing.text
    assert "agent_token" not in listing.text


def test_agent_token_stored_only_as_digest(client, app, user_headers):
    device_id, agent = enroll(client, user_headers)
    token = agent["Authorization"].split()[1]
    from app.models import Device

    stored = app.state.session_factory().get(Device, device_id).agent_token_hash
    assert token not in stored and len(stored) == 64


def test_wrong_agent_token_and_user_token_cannot_ingest(client, user_headers, device):
    assert send(client, {"Authorization": "Bearer smagent_wrong"}, event()).status_code == 401
    assert send(client, {}, event()).status_code == 401
    # A user token is not an agent credential.
    assert send(client, user_headers, event()).status_code == 401


def test_agent_token_cannot_read_user_routes(client, device):
    _, agent = device
    assert client.get("/api/v1/incidents", headers=agent).status_code == 401


def test_revoked_device_is_rejected(client, user_headers, device):
    device_id, agent = device
    assert client.post(f"/api/v1/devices/{device_id}/revoke", headers=user_headers).status_code == 200
    assert send(client, agent, event()).status_code == 401
    assert client.post("/api/v1/agent/heartbeat", json={}, headers=agent).status_code == 401


def test_token_in_query_string_is_not_accepted(client, device):
    _, agent = device
    token = agent["Authorization"].split()[1]
    r = client.post(f"/api/v1/agent/events?token={token}", json={"events": [event()]})
    assert r.status_code == 401


def test_oversized_body_rejected(client, device):
    _, agent = device
    r = client.post(
        "/api/v1/agent/events",
        content=b"{" + b" " * (600 * 1024) + b"}",
        headers={**agent, "Content-Type": "application/json"},
    )
    assert r.status_code == 413
