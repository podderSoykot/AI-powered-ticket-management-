import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from starlette.requests import Request

from app.api.v1.router import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.bootstrap_admin import ensure_bootstrap_admin
from app.db.ensure_schema import (
    ensure_buses_registration_columns,
    ensure_tickets_ai_columns,
    ensure_transport_bookings_agent_columns,
    ensure_transport_bookings_segment_columns,
    ensure_perf_indexes,
    ensure_users_avatar_url_column,
)
from app.db.session import engine
from app.features.tickets import model as _ticket_model  # noqa: F401
from app.features.transport import models as _transport_models  # noqa: F401
from app.features.users import model as _user_model  # noqa: F401
from app.services.cache import redis_client


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.agent_photos_path.mkdir(parents=True, exist_ok=True)
    settings.user_avatars_path.mkdir(parents=True, exist_ok=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await ensure_buses_registration_columns(conn)
        await ensure_transport_bookings_segment_columns(conn)
        await ensure_transport_bookings_agent_columns(conn)
        await ensure_tickets_ai_columns(conn)
        await ensure_users_avatar_url_column(conn)
        await ensure_perf_indexes(conn)
    await ensure_bootstrap_admin()
    yield
    await redis_client.aclose()
    await engine.dispose()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

_perf_log = logging.getLogger("app.perf")


@app.middleware("http")
async def perf_request_logging(request: Request, call_next):
    """Log total request time; adds X-Process-Time-Ms for quick client checks."""
    t0 = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    _perf_log.info(
        "http method=%s path=%s status=%s elapsed_ms=%.2f",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
    return response


_cors_regex = (settings.cors_origin_regex or "").strip() or None
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list(),
    allow_origin_regex=_cors_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router)


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url="/docs", status_code=307)


@app.get("/health")
async def health():
    return {"status": "ok", "service": settings.app_name}
