import json
import uuid

import pytest
import requests

from agent.collectors.process import ProcessCollector
from agent.collectors.startup import StartupCollector
from agent.config import AgentConfig, ConfigError
from agent.events import make_event
from agent.queue import EventQueue
from agent.simulate import SCENARIOS, build
from agent.transport import ApiClient, Backoff, flush


# ---------------------------------------------------------------- events

def test_event_envelope_and_stable_uuid():
    e = make_event("process_observed", "process_monitor", {"process_name": "a.exe", "pid": 1})
    uuid.UUID(e["client_event_id"])
    assert e["observed_at"].endswith("Z") and e["is_test"] is False


@pytest.mark.parametrize("key", ["password", "cmdline", "Username", "token"])
def test_sensitive_fields_refused(key):
    with pytest.raises(ValueError):
        make_event("process_observed", "process_monitor", {key: "x"})


# ---------------------------------------------------------------- collectors

def test_process_baseline_then_only_new_processes():
    snapshots = [
        {(1, 1.0): "explorer.exe", (2, 2.0): "svchost.exe"},
        {(1, 1.0): "explorer.exe", (2, 2.0): "svchost.exe", (3, 3.0): "notepad.exe"},
        {(1, 1.0): "explorer.exe", (3, 3.0): "notepad.exe"},
    ]
    c = ProcessCollector(lambda: snapshots.pop(0))
    assert c.baseline() == 2 and c.status == "available"
    events = c.poll()
    assert [e["metadata"] for e in events] == [{"process_name": "notepad.exe", "pid": 3}]
    assert c.poll() == []  # exits are not reported


def test_process_pid_reuse_is_detected():
    snaps = [{(5, 1.0): "a.exe"}, {(5, 9.0): "notepad.exe"}]
    c = ProcessCollector(lambda: snaps.pop(0))
    c.baseline()
    assert c.poll()[0]["metadata"]["process_name"] == "notepad.exe"


def test_process_collector_survives_errors():
    def boom():
        raise RuntimeError("no access")
    c = ProcessCollector(boom)
    c.baseline()
    assert c.status == "error" and c.poll() == []


def test_startup_added_and_removed():
    reads = [{("HKCU Run", "A")}, {("HKCU Run", "A"), ("HKCU Run", "B")}, {("HKCU Run", "B")}]
    c = StartupCollector(lambda: reads.pop(0))
    c.baseline()
    added = c.poll()
    assert [(e["metadata"]["change"], e["metadata"]["entry_name"]) for e in added] == [("added", "B")]
    removed = c.poll()
    assert [(e["metadata"]["change"], e["metadata"]["entry_name"]) for e in removed] == [("removed", "A")]
    assert "command" not in json.dumps(added)


# ---------------------------------------------------------------- queue

def test_queue_bounded_drops_oldest_and_counts():
    q = EventQueue(3)
    events = [make_event("demo_event", "simulation", {"n": i}, is_test=True) for i in range(5)]
    for e in events:
        q.put(e)
    assert len(q) == 3 and q.dropped == 2
    assert [e["metadata"]["n"] for e in q.peek_batch(10)] == [2, 3, 4]


def test_queue_persists_with_same_ids(tmp_path):
    q = EventQueue(10)
    e = make_event("demo_event", "simulation", {}, is_test=True)
    q.put(e)
    path = tmp_path / "q.json"
    q.save(path)
    q2 = EventQueue(10)
    assert q2.load(path) == 1
    assert q2.peek_batch(1)[0]["client_event_id"] == e["client_event_id"]
    assert not path.exists()


# ---------------------------------------------------------------- transport

class FakeResponse:
    def __init__(self, status, body=None):
        self.status_code = status
        self._body = body or {}
        self.ok = 200 <= status < 300
        self.text = json.dumps(self._body)

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, responder):
        self.responder = responder
        self.calls = []

    def post(self, url, json=None, headers=None, timeout=None):
        self.calls.append((url, json, headers))
        return self.responder(url, json)


def ok_body(payload, status="accepted"):
    return {"results": [{"client_event_id": e["client_event_id"], "status": status, "incident_ids": []} for e in payload["events"]]}


def queued(n):
    q = EventQueue(100)
    for i in range(n):
        q.put(make_event("process_observed", "process_monitor", {"process_name": f"p{i}.exe", "pid": i}))
    return q


def test_successful_flush_empties_queue_and_uses_header_auth():
    session = FakeSession(lambda url, p: FakeResponse(200, ok_body(p)))
    client = ApiClient("http://127.0.0.1:8000", "smagent_abc", session=session)
    q = queued(3)
    result = flush(client, q, 50)
    assert result.sent == 3 and len(q) == 0
    url, _, headers = session.calls[0]
    assert "smagent_abc" not in url and headers["Authorization"] == "Bearer smagent_abc"


def test_network_error_keeps_events_for_retry():
    def raise_error(url, p):
        raise requests.ConnectionError("down")
    client = ApiClient("http://127.0.0.1:8000", "smagent_x", session=FakeSession(raise_error))
    q = queued(2)
    ids = [e["client_event_id"] for e in q.peek_batch(2)]
    result = flush(client, q, 50)
    assert result.retry_later and len(q) == 2
    assert [e["client_event_id"] for e in q.peek_batch(2)] == ids  # same IDs on retry


@pytest.mark.parametrize("status", [429, 500, 503])
def test_transient_status_retries(status):
    client = ApiClient("http://127.0.0.1:8000", "smagent_x", session=FakeSession(lambda u, p: FakeResponse(status)))
    q = queued(1)
    assert flush(client, q, 50).retry_later and len(q) == 1


def test_auth_failure_keeps_events():
    client = ApiClient("http://127.0.0.1:8000", "smagent_x", session=FakeSession(lambda u, p: FakeResponse(401)))
    q = queued(2)
    r = flush(client, q, 50)
    assert r.auth_failed and len(q) == 2


def test_invalid_event_is_isolated_and_dropped():
    q = queued(3)
    bad_id = q.peek_batch(3)[1]["client_event_id"]

    def responder(url, p):
        if any(e["client_event_id"] == bad_id for e in p["events"]):
            return FakeResponse(422, {"detail": "Invalid request data."})
        return FakeResponse(200, ok_body(p))

    client = ApiClient("http://127.0.0.1:8000", "smagent_x", session=FakeSession(responder))
    r = flush(client, q, 50)
    assert r.sent == 2 and r.rejected == 1 and len(q) == 0 and q.rejected == 1


def test_duplicates_are_acknowledged():
    client = ApiClient("http://127.0.0.1:8000", "smagent_x", session=FakeSession(lambda u, p: FakeResponse(200, ok_body(p, "duplicate"))))
    q = queued(2)
    r = flush(client, q, 50)
    assert r.duplicates == 2 and len(q) == 0


def test_backoff_grows_and_resets():
    b = Backoff(base=2, maximum=10)
    delays = [b.fail(now=0) for _ in range(5)]
    assert delays[0] < delays[2] and max(delays) <= 12
    assert not b.ready(now=0)
    b.succeed()
    assert b.ready(now=0)


# ---------------------------------------------------------------- config and simulation

def test_config_rejects_cleartext_to_remote_host_and_bad_token():
    with pytest.raises(ConfigError):
        AgentConfig(agent_token="").validate()
    with pytest.raises(ConfigError):
        AgentConfig(agent_token="smagent_x", backend_url="http://192.168.1.5:8000").validate()
    AgentConfig(agent_token="smagent_x", backend_url="http://127.0.0.1:8000").validate()
    AgentConfig(agent_token="smagent_x", backend_url="https://monitor.lan").validate()


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
def test_simulation_events_are_labelled(scenario):
    for e in build(scenario):
        assert e["is_test"] is True and e["source"] == "simulation"
