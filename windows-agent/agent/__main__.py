"""SentinelMesh agent entry point.

    python -m agent run                 start monitoring (visible terminal, Ctrl+C to stop)
    python -m agent simulate <scenario> send clearly labelled test events
    python -m agent check               verify configuration and backend connection
"""
from __future__ import annotations

import argparse
import logging
import platform
import sys
import time

from . import __version__
from .collectors.process import ProcessCollector
from .collectors.startup import StartupCollector
from .config import ConfigError, load_config
from .queue import EventQueue
from .simulate import SCENARIOS, build
from .transport import ApiClient, Backoff, flush

log = logging.getLogger("sentinelmesh.agent")

NOTICE = """
==================================================================
 SentinelMesh monitoring agent {version}
------------------------------------------------------------------
 This computer is being monitored for an educational security demo.
 Collected: names and PIDs of newly started processes, names of
 added/removed startup entries, and a heartbeat with agent status.
 NOT collected: command lines, file contents, usernames, passwords,
 keystrokes or browsing history.
 Data goes only to: {backend}
 The agent never blocks, kills or changes anything.
 Stop at any time with Ctrl+C. Nothing is installed or auto-started.
==================================================================
"""


def run(config, accept_notice: bool) -> int:
    print(NOTICE.format(version=__version__, backend=config.backend_url))
    if not accept_notice:
        answer = input("Type YES to confirm this computer may be monitored: ").strip()
        if answer != "YES":
            print("Not confirmed. Exiting without collecting anything.")
            return 1

    client = ApiClient(config.backend_url, config.agent_token, config.request_timeout_seconds)
    queue = EventQueue(config.queue_max_events)
    restored = queue.load(config.queue_path)
    if restored:
        log.info("Restored %d unsent event(s) from the previous run.", restored)

    collectors = [ProcessCollector(), StartupCollector()]
    for c in collectors:
        count = c.baseline()
        log.info("Collector %-8s %-11s baseline: %d item(s)", c.name, c.status, count)
    log.info("Collector %-8s %-11s (Windows Security log needs admin rights; use simulation)", "security_log", "unavailable")

    backoff = Backoff()
    last = {"process": 0.0, "startup": 0.0, "heartbeat": 0.0}
    intervals = {"process": config.process_poll_seconds, "startup": config.startup_poll_seconds}

    def heartbeat() -> None:
        status = {c.name: c.status for c in collectors}
        status["security_log"] = "unavailable"
        ok = client.heartbeat({
            "agent_version": __version__,
            "collectors": status,
            "queue_depth": len(queue),
            "dropped_events": queue.dropped,
        })
        log.info("Heartbeat %s | queued=%d sent=%d dropped=%d rejected=%d",
                 "ok" if ok else "FAILED", len(queue), queue.sent, queue.dropped, queue.rejected)

    log.info("Monitoring started. Press Ctrl+C to stop.")
    try:
        while True:
            now = time.monotonic()
            for c in collectors:
                if now - last[c.name] >= intervals[c.name]:
                    last[c.name] = now
                    for event in c.poll():
                        queue.put(event)
                        meta = event["metadata"]
                        log.info("Observed %s %s", event["event_type"], meta.get("process_name") or meta.get("entry_name"))
            if now - last["heartbeat"] >= config.heartbeat_seconds:
                last["heartbeat"] = now
                heartbeat()
            if len(queue) and backoff.ready(now):
                result = flush(client, queue, config.batch_size)
                if result.retry_later:
                    delay = backoff.fail()
                    log.warning("Will retry sending in %.0f s (%d queued).", delay, len(queue))
                else:
                    backoff.succeed()
                    if result.incident_ids:
                        log.info("Backend raised/updated incident(s): %s", ", ".join(sorted(set(result.incident_ids))))
            time.sleep(0.5)
    except KeyboardInterrupt:
        log.info("Stopping...")
    finally:
        if len(queue):
            try:
                flush(client, queue, config.batch_size)
            except Exception:
                pass
        if len(queue):
            queue.save(config.queue_path)
            log.info("Saved %d unsent event(s) to %s; they will be sent next time.", len(queue), config.queue_path)
        log.info("Agent stopped. Sent=%d dropped=%d rejected=%d", queue.sent, queue.dropped, queue.rejected)
    return 0


def simulate(config, scenario: str) -> int:
    client = ApiClient(config.backend_url, config.agent_token, config.request_timeout_seconds)
    events = build(scenario)
    status, body = client.send_batch(events)
    if status != "ok":
        print(f"Simulation failed ({status}): {body}")
        return 1
    incidents = sorted({i for r in body["results"] for i in r["incident_ids"]})
    print(f"[SIMULATION] scenario={scenario}: {body['accepted']} accepted, {body['duplicates']} duplicate(s).")
    print(f"[SIMULATION] incident(s) raised/updated: {', '.join(incidents) if incidents else 'none'}")
    return 0


def check(config) -> int:
    client = ApiClient(config.backend_url, config.agent_token, config.request_timeout_seconds)
    print(f"Agent {__version__} on {platform.system()} {platform.release()} -> {config.backend_url}")
    ok = client.heartbeat({"agent_version": __version__, "collectors": {}, "queue_depth": 0, "dropped_events": 0})
    print("Backend connection and agent token: OK" if ok else "Backend connection or agent token FAILED")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(prog="python -m agent", description="SentinelMesh Windows agent")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run", help="start monitoring in this terminal")
    p.add_argument("--accept-notice", action="store_true", help="skip the YES confirmation prompt")
    p = sub.add_parser("simulate", help="send labelled synthetic test events")
    p.add_argument("scenario", choices=sorted(SCENARIOS))
    sub.add_parser("check", help="check configuration and backend connection")
    sub.add_parser("scenarios", help="list simulation scenarios")
    args = parser.parse_args(argv)

    if args.command == "scenarios":
        for name, text in SCENARIOS.items():
            print(f"  {name:<14} {text}")
        return 0
    try:
        config = load_config()
        config.validate()
    except ConfigError as exc:
        print(f"Configuration error: {exc}")
        return 2
    if args.command == "run":
        return run(config, args.accept_notice)
    if args.command == "simulate":
        return simulate(config, args.scenario)
    return check(config)


if __name__ == "__main__":
    sys.exit(main())
