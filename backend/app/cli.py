"""Administration commands.

    python -m app.cli create-user <username>        (administrator; asks for the password)
    python -m app.cli create-user <username> --viewer   (view-only account for sharing)
    python -m app.cli list-users
    python -m app.cli disable-user <username>   /   enable-user <username>
    python -m app.cli enroll-device "<name>" [--os "Windows 11"]
    python -m app.cli list-devices
    python -m app.cli revoke-device <device_id>
    python -m app.cli purge-events
"""
from __future__ import annotations

import argparse
import getpass
import sys

from sqlalchemy import select

from .config import Settings
from .database import Base, make_engine, make_session_factory
from .models import Device, User
from .security import agent_token_digest, generate_agent_token, hash_password, password_problems
from .services import device_status, purge_old_events


def _session(settings: Settings):
    engine = make_engine(settings.database_url, write_first=True)
    Base.metadata.create_all(engine)
    return make_session_factory(engine)()


def create_user(settings: Settings, username: str, password: str | None, viewer: bool = False) -> int:
    db = _session(settings)
    if db.scalar(select(User).where(User.username == username)):
        print(f"User '{username}' already exists.")
        return 1
    if password is None:
        password = getpass.getpass("New password: ")
        if password != getpass.getpass("Repeat password: "):
            print("Passwords do not match.")
            return 1
    problems = password_problems(password)
    if problems:
        print("Password must have: " + ", ".join(problems) + ".")
        return 1
    db.add(User(username=username, password_hash=hash_password(password), is_admin=not viewer))
    db.commit()
    if viewer:
        print(f"Created view-only user '{username}' (can review incidents, cannot change them).")
    else:
        print(f"Created administrator '{username}'.")
    return 0


def list_users(settings: Settings) -> int:
    db = _session(settings)
    users = list(db.scalars(select(User).order_by(User.created_at)))
    if not users:
        print("No users.")
    for u in users:
        role = "administrator" if u.is_admin else "view-only"
        state = "enabled" if u.enabled else "DISABLED"
        print(f"{u.username:<20} {role:<14} {state}")
    return 0


def set_user_enabled(settings: Settings, username: str, enabled: bool) -> int:
    db = _session(settings)
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        print(f"User '{username}' not found.")
        return 1
    user.enabled = enabled
    db.commit()
    if enabled:
        print(f"Enabled '{username}'.")
    else:
        print(f"Disabled '{username}'. Their sign-in stops working immediately.")
    return 0


def enroll_device(settings: Settings, name: str, os_name: str) -> int:
    db = _session(settings)
    token = generate_agent_token()
    device = Device(display_name=name, os=os_name, agent_token_hash=agent_token_digest(token))
    db.add(device)
    db.commit()
    print(f"Enrolled device '{name}' with ID {device.id}")
    print()
    print("Agent token (shown ONLY now; store it in windows-agent/agent.local.json):")
    print(token)
    return 0


def list_devices(settings: Settings) -> int:
    db = _session(settings)
    devices = list(db.scalars(select(Device).order_by(Device.enrolled_at)))
    if not devices:
        print("No devices enrolled.")
    for d in devices:
        print(f"{d.id}  {d.display_name:<25} {device_status(d, settings).value:<10} last seen: {d.last_seen_at}")
    return 0


def revoke_device(settings: Settings, device_id: str) -> int:
    db = _session(settings)
    device = db.get(Device, device_id)
    if device is None:
        print("Device not found.")
        return 1
    device.enabled = False
    db.commit()
    print(f"Revoked device '{device.display_name}'. Its agent token no longer works.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="SentinelMesh administration")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("create-user", help="create the administrator account")
    p.add_argument("username")
    p.add_argument("--password", help=argparse.SUPPRESS)  # for automated tests only
    p.add_argument("--viewer", action="store_true", help="view-only account (cannot change incidents)")
    sub.add_parser("list-users")
    p = sub.add_parser("disable-user")
    p.add_argument("username")
    p = sub.add_parser("enable-user")
    p.add_argument("username")
    p = sub.add_parser("enroll-device", help="register an endpoint and print its agent token")
    p.add_argument("name")
    p.add_argument("--os", default="Windows")
    sub.add_parser("list-devices")
    p = sub.add_parser("revoke-device")
    p.add_argument("device_id")
    sub.add_parser("purge-events", help="apply the retention policy now")

    args = parser.parse_args(argv)
    settings = Settings.from_env()
    if args.command == "create-user":
        return create_user(settings, args.username, args.password, args.viewer)
    if args.command == "list-users":
        return list_users(settings)
    if args.command in ("disable-user", "enable-user"):
        return set_user_enabled(settings, args.username, args.command == "enable-user")
    if args.command == "enroll-device":
        return enroll_device(settings, args.name, args.os)
    if args.command == "list-devices":
        return list_devices(settings)
    if args.command == "revoke-device":
        return revoke_device(settings, args.device_id)
    if args.command == "purge-events":
        print(f"Removed {purge_old_events(_session(settings), settings)} unreferenced old event(s).")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
