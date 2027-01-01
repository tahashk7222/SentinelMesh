"""View-only accounts: used when the app is shared through a public link."""
from app import cli
from tests.conftest import PASSWORD, event, login, make_settings, send


def make_incident(client, agent):
    r = send(client, agent, event("process_observed", process_name="notepad.exe", pid=7)).json()
    return r["results"][0]["incident_ids"][0]


def test_login_reports_role(client):
    admin = client.post("/api/v1/auth/login", json={"username": "admin", "password": PASSWORD}).json()
    viewer = client.post("/api/v1/auth/login", json={"username": "viewer", "password": PASSWORD}).json()
    assert admin["is_admin"] is True
    assert viewer["is_admin"] is False


def test_viewer_can_read_everything(client, device):
    _, agent = device
    incident_id = make_incident(client, agent)
    headers = login(client, "viewer")
    for path in ["/api/v1/dashboard", "/api/v1/incidents", "/api/v1/devices", "/api/v1/rules", "/api/v1/events",
                 f"/api/v1/incidents/{incident_id}"]:
        assert client.get(path, headers=headers).status_code == 200, path


def test_viewer_cannot_change_status_and_no_history_is_added(client, device, user_headers):
    _, agent = device
    incident_id = make_incident(client, agent)
    viewer = login(client, "viewer")
    r = client.patch(f"/api/v1/incidents/{incident_id}/status", json={"status": "RESOLVED", "note": "x"}, headers=viewer)
    assert r.status_code == 403
    assert "View-only" in r.json()["detail"]
    detail = client.get(f"/api/v1/incidents/{incident_id}", headers=user_headers).json()
    assert detail["status"] == "OPEN" and len(detail["history"]) == 1


def test_viewer_cannot_enroll_or_revoke(client, device):
    device_id, _ = device
    viewer = login(client, "viewer")
    assert client.post("/api/v1/devices/enroll", json={"display_name": "X"}, headers=viewer).status_code == 403
    assert client.post(f"/api/v1/devices/{device_id}/revoke", headers=viewer).status_code == 403


def test_cli_creates_viewer_and_disables_user(tmp_path, monkeypatch, capsys):
    settings = make_settings(tmp_path)
    monkeypatch.setattr(cli.Settings, "from_env", classmethod(lambda cls: settings))
    assert cli.main(["create-user", "friend", "--viewer", "--password", "Viewer-Pass-2026"]) == 0
    assert cli.main(["create-user", "boss", "--password", "Admin-Pass-2026"]) == 0
    assert cli.main(["list-users"]) == 0
    out = capsys.readouterr().out
    assert "friend" in out and "view-only" in out and "boss" in out and "administrator" in out

    from fastapi.testclient import TestClient
    from app.main import create_app

    with TestClient(create_app(settings)) as c:
        r = c.post("/api/v1/auth/login", json={"username": "friend", "password": "Viewer-Pass-2026"})
        assert r.status_code == 200 and r.json()["is_admin"] is False
        token = {"Authorization": f"Bearer {r.json()['access_token']}"}
        assert cli.main(["disable-user", "friend"]) == 0
        # Disabled immediately: the existing token stops working and new logins fail.
        assert c.get("/api/v1/incidents", headers=token).status_code == 401
        assert c.post("/api/v1/auth/login", json={"username": "friend", "password": "Viewer-Pass-2026"}).status_code == 401
