from datetime import datetime, timedelta, timezone

from tests.conftest import event, send


def test_valid_event_is_accepted(client, device):
    _, agent = device
    r = send(client, agent, event("process_observed", process_name="calc.exe", pid=10))
    assert r.status_code == 200
    body = r.json()
    assert body["accepted"] == 1 and body["duplicates"] == 0
    assert body["results"][0]["status"] == "accepted"
    assert body["results"][0]["incident_ids"] == []  # benign process: no incident


def test_duplicate_client_event_id_is_not_stored_twice(client, user_headers, device):
    _, agent = device
    e = event("process_observed", process_name="notepad.exe", pid=1)
    first = send(client, agent, e).json()
    second = send(client, agent, e).json()
    assert first["results"][0]["status"] == "accepted"
    assert second["results"][0]["status"] == "duplicate"
    assert second["results"][0]["event_id"] == first["results"][0]["event_id"]
    assert client.get("/api/v1/events", headers=user_headers).json()["total"] == 1
    assert client.get("/api/v1/incidents", headers=user_headers).json()["total"] == 1


def test_duplicate_inside_one_batch(client, user_headers, device):
    _, agent = device
    e = event("process_observed", process_name="calc.exe")
    body = send(client, agent, e, e).json()
    assert [r["status"] for r in body["results"]] == ["accepted", "duplicate"]


def test_same_client_id_on_two_devices_is_isolated(client, user_headers):
    from tests.conftest import enroll

    _, agent_a = enroll(client, user_headers, "A")
    _, agent_b = enroll(client, user_headers, "B")
    e = event("process_observed", process_name="calc.exe")
    assert send(client, agent_a, e).json()["results"][0]["status"] == "accepted"
    assert send(client, agent_b, e).json()["results"][0]["status"] == "accepted"


def test_invalid_payloads_are_rejected(client, device):
    _, agent = device
    bad = [
        {**event(), "client_event_id": "not-a-uuid"},
        {**event(), "event_type": "keylogger"},
        {**event(), "observed_at": "2026-12-25T10:00:00"},  # no timezone
        {**event(), "source": "Bad Source!"},
        {**event(), "unexpected": 1},
        event("process_observed", source="simulation", is_test=False),  # unlabelled simulation
        event("process_observed", password="hunter2"),  # sensitive key
        event("process_observed", cmdline="secret args"),
        event("process_observed", note="x" * 300),  # oversized string
        event("process_observed", nested={"a": {"b": {"c": 1}}}),  # too deep
    ]
    for payload in bad:
        r = send(client, agent, payload)
        assert r.status_code == 422, (payload, r.text)
        assert "detail" in r.json()


def test_empty_and_oversized_batches(client, device, settings):
    _, agent = device
    assert client.post("/api/v1/agent/events", json={"events": []}, headers=agent).status_code == 422
    many = [event() for _ in range(settings.max_batch_size + 1)]
    assert client.post("/api/v1/agent/events", json={"events": many}, headers=agent).status_code == 422


def test_future_timestamp_rejected(client, device):
    _, agent = device
    e = event()
    e["observed_at"] = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    assert send(client, agent, e).status_code == 422


def test_device_identity_comes_from_token(client, user_headers, device):
    device_id, agent = device
    e = event("process_observed", process_name="calc.exe")
    e["device_id"] = "someone-else"  # extra fields are forbidden
    assert send(client, agent, e).status_code == 422
    send(client, agent, event("process_observed", process_name="calc.exe"))
    items = client.get("/api/v1/events", headers=user_headers).json()["items"]
    assert items[0]["device_id"] == device_id


def test_heartbeat_updates_status_and_collectors(client, user_headers, device):
    device_id, agent = device
    before = client.get("/api/v1/devices", headers=user_headers).json()[0]
    assert before["status"] == "NEVER_SEEN"
    r = client.post(
        "/api/v1/agent/heartbeat",
        json={"agent_version": "0.1.0", "collectors": {"process": "available", "security_log": "unavailable"}, "queue_depth": 2},
        headers=agent,
    )
    assert r.status_code == 200 and r.json()["device_id"] == device_id
    after = client.get("/api/v1/devices", headers=user_headers).json()[0]
    assert after["status"] == "ONLINE"
    assert after["collectors"] == {"process": "available", "security_log": "unavailable"}
    assert after["queue_depth"] == 2


def test_heartbeat_validation(client, device):
    _, agent = device
    assert client.post("/api/v1/agent/heartbeat", json={"collectors": {"process": "hacked"}}, headers=agent).status_code == 422
    assert client.post("/api/v1/agent/heartbeat", json={"queue_depth": -1}, headers=agent).status_code == 422


def test_agent_rate_limit(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from app.models import User
    from app.security import hash_password
    from tests.conftest import PASSWORD, enroll, login, make_settings

    app = create_app(make_settings(tmp_path, agent_rate_limit_per_minute=3))
    db = app.state.session_factory()
    db.add(User(username="admin", password_hash=hash_password(PASSWORD)))
    db.commit()
    with TestClient(app) as c:
        _, agent = enroll(c, login(c))
        codes = [c.post("/api/v1/agent/heartbeat", json={}, headers=agent).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
