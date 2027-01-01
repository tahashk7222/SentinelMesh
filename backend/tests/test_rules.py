from datetime import timedelta

from app.database import utcnow
from app.models import Device
from app.services import check_heartbeats
from tests.conftest import enroll, event, send


def incidents(client, headers, **params):
    return client.get("/api/v1/incidents", headers=headers, params=params).json()


def rule_ids(client, headers):
    return sorted(i["rule_id"] for i in incidents(client, headers)["items"])


# ---------------------------------------------------------------- DEMO-001

def test_demo_process_creates_one_low_incident(client, user_headers, device):
    _, agent = device
    r = send(client, agent, event("process_observed", process_name="notepad.exe", pid=42)).json()
    assert len(r["results"][0]["incident_ids"]) == 1
    page = incidents(client, user_headers)
    assert page["total"] == 1
    inc = page["items"][0]
    assert inc["rule_id"] == "DEMO-001" and inc["severity"] == "LOW" and inc["status"] == "OPEN"
    assert inc["is_simulated"] is False


def test_demo_rule_is_case_insensitive_and_ignores_benign(client, user_headers, device):
    _, agent = device
    send(client, agent, event("process_observed", process_name="chrome.exe"))
    assert incidents(client, user_headers)["total"] == 0
    send(client, agent, event("process_observed", process_name="NOTEPAD.EXE"))
    assert rule_ids(client, user_headers) == ["DEMO-001"]


def test_repeat_demo_launches_are_grouped(client, user_headers, device):
    _, agent = device
    for _ in range(3):
        send(client, agent, event("process_observed", process_name="notepad.exe"))
    page = incidents(client, user_headers)
    assert page["total"] == 1
    assert page["items"][0]["evidence_count"] == 3


def test_resolved_incident_is_not_reused(client, user_headers, device):
    _, agent = device
    first = send(client, agent, event("process_observed", process_name="notepad.exe")).json()["results"][0]["incident_ids"][0]
    client.patch(f"/api/v1/incidents/{first}/status", json={"status": "RESOLVED"}, headers=user_headers)
    second = send(client, agent, event("process_observed", process_name="notepad.exe")).json()["results"][0]["incident_ids"][0]
    assert second != first


# ---------------------------------------------------------------- LOGIN-001

def test_login_threshold_boundary_four_vs_five(client, user_headers, device):
    _, agent = device
    for i in range(4):
        send(client, agent, event("failed_login", minutes_ago=4 - i))
    assert incidents(client, user_headers)["total"] == 0  # 4 failures: below threshold
    send(client, agent, event("failed_login", minutes_ago=0))
    page = incidents(client, user_headers)
    assert page["total"] == 1
    assert page["items"][0]["rule_id"] == "LOGIN-001"
    assert page["items"][0]["severity"] == "MEDIUM"
    assert page["items"][0]["evidence_count"] == 5


def test_login_failures_outside_window_do_not_count(client, user_headers, device):
    _, agent = device
    for minutes in (20, 15, 10, 6):  # spread out: never 5 within 5 minutes
        send(client, agent, event("failed_login", minutes_ago=minutes))
    send(client, agent, event("failed_login", minutes_ago=0))
    assert incidents(client, user_headers)["total"] == 0


def test_login_failures_are_isolated_per_device(client, user_headers):
    _, a = enroll(client, user_headers, "A")
    _, b = enroll(client, user_headers, "B")
    for i in range(3):
        send(client, a, event("failed_login", minutes_ago=i * 0.5))
        send(client, b, event("failed_login", minutes_ago=i * 0.5))
    assert incidents(client, user_headers)["total"] == 0


def test_further_failures_extend_existing_incident(client, user_headers, device):
    _, agent = device
    for _ in range(7):
        send(client, agent, event("failed_login"))
    page = incidents(client, user_headers)
    assert page["total"] == 1
    assert page["items"][0]["evidence_count"] == 7


# ---------------------------------------------------------------- simulation separation

def test_simulated_events_never_mix_with_real(client, user_headers, device):
    _, agent = device
    for _ in range(3):
        send(client, agent, event("failed_login"))
    for _ in range(3):
        send(client, agent, event("failed_login", is_test=True))
    assert incidents(client, user_headers)["total"] == 0  # 3 real + 3 test is NOT 6
    for _ in range(2):
        send(client, agent, event("failed_login", is_test=True))
    page = incidents(client, user_headers)
    assert page["total"] == 1 and page["items"][0]["is_simulated"] is True


# ---------------------------------------------------------------- STARTUP-001 and CORR-001

def test_startup_added_is_medium_and_removed_is_ignored(client, user_headers, device):
    _, agent = device
    send(client, agent, event("startup_change", change="removed", entry_name="Old"))
    assert incidents(client, user_headers)["total"] == 0
    send(client, agent, event("startup_change", change="added", entry_name="Updater", location="HKCU Run"))
    page = incidents(client, user_headers)
    assert page["items"][0]["rule_id"] == "STARTUP-001" and page["items"][0]["severity"] == "MEDIUM"


def test_correlation_rule_raises_high(client, user_headers, device):
    _, agent = device
    send(client, agent, event("startup_change", minutes_ago=8, change="added", entry_name="X"))
    for i in range(5):
        send(client, agent, event("failed_login", minutes_ago=4 - i * 0.5))
    ids = rule_ids(client, user_headers)
    assert ids == ["CORR-001", "LOGIN-001", "STARTUP-001"]
    high = incidents(client, user_headers, severity="HIGH")["items"]
    assert len(high) == 1 and high[0]["evidence_count"] == 6


def test_correlation_needs_both_within_ten_minutes(client, user_headers, device):
    _, agent = device
    send(client, agent, event("startup_change", minutes_ago=15, change="added", entry_name="X"))
    for _ in range(5):
        send(client, agent, event("failed_login"))
    assert "CORR-001" not in rule_ids(client, user_headers)


# ---------------------------------------------------------------- DEVICE-001

def test_missed_heartbeats_raise_one_alert_until_device_returns(client, user_headers, device, app, settings):
    device_id, agent = device
    client.post("/api/v1/agent/heartbeat", json={}, headers=agent)
    db = app.state.session_factory()

    assert check_heartbeats(db, settings, utcnow() + timedelta(seconds=60)) == []  # within 90 s
    created = check_heartbeats(db, settings, utcnow() + timedelta(seconds=120))
    assert len(created) == 1
    assert check_heartbeats(db, settings, utcnow() + timedelta(seconds=300)) == []  # suppressed

    detail = client.get(f"/api/v1/incidents/{created[0]}", headers=user_headers).json()
    assert detail["rule_id"] == "DEVICE-001" and detail["severity"] == "LOW"
    assert "not a security threat" in " ".join(detail["explanation"]["guidance"])

    # Heartbeat resumes: suppression clears and a history note is added.
    client.post("/api/v1/agent/heartbeat", json={}, headers=agent)
    detail = client.get(f"/api/v1/incidents/{created[0]}", headers=user_headers).json()
    assert any("Heartbeat resumed" in h["note"] for h in detail["history"])
    db.expire_all()
    assert db.get(Device, device_id).heartbeat_alert_active is False


def test_never_seen_device_does_not_alert(client, device, app, settings):
    db = app.state.session_factory()
    assert check_heartbeats(db, settings, utcnow() + timedelta(hours=1)) == []
