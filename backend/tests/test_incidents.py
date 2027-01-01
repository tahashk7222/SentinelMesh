from datetime import timedelta

from fastapi.testclient import TestClient

from app.database import utcnow
from app.main import create_app
from app.models import Event
from app.services import purge_old_events
from tests.conftest import event, login, send


def make_incident(client, agent):
    r = send(client, agent, event("process_observed", process_name="notepad.exe", pid=7)).json()
    return r["results"][0]["incident_ids"][0]


def test_incident_detail_has_evidence_history_and_explanation(client, user_headers, device):
    _, agent = device
    incident_id = make_incident(client, agent)
    r = client.get(f"/api/v1/incidents/{incident_id}", headers=user_headers)
    assert r.status_code == 200
    d = r.json()
    assert d["rule_id"] == "DEMO-001" and d["device_name"] == "Lab-PC"
    assert d["evidence"][0]["metadata"]["process_name"] == "notepad.exe"
    assert d["history"][0]["new_status"] == "OPEN" and d["history"][0]["username"] is None
    assert d["explanation"]["guidance"] and "not proof" in d["explanation"]["disclaimer"]
    assert d["created_at"].endswith("Z")


def test_missing_incident_returns_404(client, user_headers):
    assert client.get("/api/v1/incidents/does-not-exist", headers=user_headers).status_code == 404
    r = client.patch("/api/v1/incidents/nope/status", json={"status": "RESOLVED"}, headers=user_headers)
    assert r.status_code == 404


def test_full_lifecycle_with_notes(client, user_headers, device):
    _, agent = device
    incident_id = make_incident(client, agent)
    url = f"/api/v1/incidents/{incident_id}/status"

    r = client.patch(url, json={"status": "INVESTIGATING", "note": "Checking with owner"}, headers=user_headers)
    assert r.status_code == 200 and r.json()["status"] == "INVESTIGATING"
    r = client.patch(url, json={"status": "RESOLVED", "note": "I opened Notepad myself"}, headers=user_headers)
    d = r.json()
    assert d["status"] == "RESOLVED" and d["resolved_at"]
    assert [h["new_status"] for h in d["history"]] == ["OPEN", "INVESTIGATING", "RESOLVED"]
    assert d["history"][2]["note"] == "I opened Notepad myself"
    assert d["history"][2]["username"] == "admin"

    # Reopen is allowed and clears resolved_at.
    d = client.patch(url, json={"status": "OPEN", "note": "Reopened"}, headers=user_headers).json()
    assert d["status"] == "OPEN" and d["resolved_at"] is None


def test_invalid_transitions_return_409_and_add_no_history(client, user_headers, device):
    _, agent = device
    incident_id = make_incident(client, agent)
    url = f"/api/v1/incidents/{incident_id}/status"
    assert client.patch(url, json={"status": "OPEN"}, headers=user_headers).status_code == 409
    client.patch(url, json={"status": "RESOLVED"}, headers=user_headers)
    assert client.patch(url, json={"status": "INVESTIGATING"}, headers=user_headers).status_code == 409
    d = client.get(f"/api/v1/incidents/{incident_id}", headers=user_headers).json()
    assert len(d["history"]) == 2


def test_status_validation(client, user_headers, device):
    _, agent = device
    url = f"/api/v1/incidents/{make_incident(client, agent)}/status"
    assert client.patch(url, json={"status": "DELETED"}, headers=user_headers).status_code == 422
    assert client.patch(url, json={"status": "RESOLVED", "note": "x" * 1001}, headers=user_headers).status_code == 422


def test_list_filters_and_pagination(client, user_headers, device):
    _, agent = device
    make_incident(client, agent)
    send(client, agent, event("startup_change", change="added", entry_name="A"))
    page = client.get("/api/v1/incidents", headers=user_headers, params={"limit": 1}).json()
    assert page["total"] == 2 and len(page["items"]) == 1 and page["limit"] == 1
    newest_first = client.get("/api/v1/incidents", headers=user_headers).json()["items"]
    assert newest_first[0]["rule_id"] == "STARTUP-001"
    medium = client.get("/api/v1/incidents", headers=user_headers, params={"severity": "MEDIUM"}).json()
    assert [i["rule_id"] for i in medium["items"]] == ["STARTUP-001"]
    assert client.get("/api/v1/incidents", headers=user_headers, params={"status": "RESOLVED"}).json()["total"] == 0
    assert client.get("/api/v1/incidents", headers=user_headers, params={"limit": 1000}).status_code == 422
    assert client.get("/api/v1/incidents", headers=user_headers, params={"severity": "EXTREME"}).status_code == 422


def test_dashboard_counts(client, user_headers, device):
    _, agent = device
    client.post("/api/v1/agent/heartbeat", json={}, headers=agent)
    make_incident(client, agent)
    send(client, agent, event("startup_change", change="added", entry_name="A"))
    d = client.get("/api/v1/dashboard", headers=user_headers).json()
    assert d["devices_total"] == 1 and d["devices_online"] == 1
    assert d["open_incidents"] == 2
    assert d["open_by_severity"] == {"LOW": 1, "MEDIUM": 1, "HIGH": 0}
    assert d["incidents_by_status"]["OPEN"] == 2
    assert d["events_last_24h"] == 2
    assert len(d["recent_incidents"]) == 2


def test_rules_catalog(client, user_headers):
    rules = client.get("/api/v1/rules", headers=user_headers).json()
    assert {r["rule_id"] for r in rules} == {"DEMO-001", "STARTUP-001", "LOGIN-001", "DEVICE-001", "CORR-001"}


def test_data_persists_across_restart(tmp_path, settings, app):
    with TestClient(app) as c:
        headers = login(c)
        _, agent = __import__("tests.conftest", fromlist=["enroll"]).enroll(c, headers)
        incident_id = make_incident(c, agent)
    app.state.engine.dispose()

    restarted = create_app(settings)
    with TestClient(restarted) as c:
        headers = login(c)
        assert c.get(f"/api/v1/incidents/{incident_id}", headers=headers).status_code == 200
        assert c.get("/api/v1/events", headers=headers).json()["total"] == 1


def test_retention_keeps_incident_evidence(client, user_headers, device, app, settings):
    _, agent = device
    make_incident(client, agent)  # evidence event
    send(client, agent, event("process_observed", process_name="calc.exe"))  # unreferenced
    db = app.state.session_factory()
    future = utcnow() + timedelta(days=settings.retention_days + 1)
    removed = purge_old_events(db, settings, now=future)
    assert removed == 1
    remaining = db.query(Event).all()
    assert len(remaining) == 1 and remaining[0].metadata_json["process_name"] == "notepad.exe"


def test_status_change_also_accepts_post(client, user_headers, device):
    _, agent = device
    incident_id = make_incident(client, agent)
    r = client.post(f"/api/v1/incidents/{incident_id}/status", json={"status": "RESOLVED", "note": "via POST"}, headers=user_headers)
    assert r.status_code == 200 and r.json()["status"] == "RESOLVED"


def test_large_responses_are_compressed(client, user_headers):
    r = client.get("/api/v1/rules", headers={**user_headers, "Accept-Encoding": "gzip"})
    assert r.status_code == 200
    assert r.headers.get("content-encoding") == "gzip"
    assert len(r.json()) == 5  # httpx decompresses transparently
