"""FastAPI application factory.

Run locally (loopback only):  uvicorn app.main:build --factory --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from . import __version__
from .config import Settings
from .database import Base, make_engine, make_session_factory
from .routes import agent, auth, devices, incidents
from .security import RateLimiter
from .services import check_heartbeats, purge_old_events

log = logging.getLogger("sentinelmesh")

MAX_BODY_BYTES = 512 * 1024
API_PREFIX = "/api/v1"


async def _background_loop(app: FastAPI) -> None:
    """Checks heartbeats (DEVICE-001) every interval and applies retention hourly."""
    settings: Settings = app.state.settings
    ticks = 0
    while True:
        await asyncio.sleep(settings.heartbeat_interval_seconds)
        ticks += 1
        db = app.state.session_factory()
        try:
            created = check_heartbeats(db, settings)
            if created:
                log.info("DEVICE-001 raised %d incident(s)", len(created))
            if ticks % max(1, 3600 // settings.heartbeat_interval_seconds) == 0:
                removed = purge_old_events(db, settings)
                if removed:
                    log.info("Retention removed %d unreferenced event(s)", removed)
        except Exception:  # keep the loop alive; log and continue
            log.exception("Background check failed")
            db.rollback()
        finally:
            db.close()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(_background_loop(app)) if settings.background_tasks else None
        yield
        if task:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        engine.dispose()

    app = FastAPI(
        title="SentinelMesh API",
        version=__version__,
        description="Local-first educational endpoint security monitoring backend.",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.limiter = RateLimiter()

    # Compress larger JSON responses (incident lists, details): far fewer bytes over slow tunnels.
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    @app.middleware("http")
    async def limit_body_size(request: Request, call_next):
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
            return JSONResponse(status_code=413, content={"detail": "Request body too large."})
        return await call_next(request)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_request: Request, exc: RequestValidationError):
        # Return readable messages without echoing submitted values back.
        errors = [
            {"field": ".".join(str(p) for p in err.get("loc", []) if p != "body"), "message": err.get("msg", "")}
            for err in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": "Invalid request data.", "errors": errors})

    @app.get("/health", tags=["health"])
    def health():
        return {"status": "ok", "version": __version__}

    for router in (auth.router, devices.router, agent.router, incidents.router):
        app.include_router(router, prefix=API_PREFIX)

    return app


def build() -> FastAPI:
    """Entry point for: uvicorn app.main:build --factory --host 127.0.0.1 --port 8000"""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    return create_app()
