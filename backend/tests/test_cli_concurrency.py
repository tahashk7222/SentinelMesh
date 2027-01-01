"""The user tool must work while the backend is running and writing."""
import threading, time, uuid

from sqlalchemy import select

from app.cli import create_user
from app.config import Settings
from app.database import Base, make_engine, make_session_factory
from app.models import Device, User


def test_create_user_while_backend_writes(tmp_path):
    url = f"sqlite:///{tmp_path/'live.db'}"
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    stop = threading.Event()

    def backend_writes():  # like the agent sending events every moment
        while not stop.is_set():
            with factory() as s:
                s.add(Device(display_name="pc", os="w", agent_token_hash=uuid.uuid4().hex))
                s.commit()
            time.sleep(0.002)

    t = threading.Thread(target=backend_writes); t.start()
    try:
        for i in range(5):
            assert create_user(Settings(database_url=url), f"Friend{i}", "Strong-Pass-2026", viewer=True) == 0
    finally:
        stop.set(); t.join()
    with factory() as s:
        names = set(s.scalars(select(User.username)))
    assert {f"Friend{i}" for i in range(5)} <= names
