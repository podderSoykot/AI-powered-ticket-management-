"""Smoke-test ``DATABASE_URL``. Run from repo root: ``python connect_db.py``"""

from __future__ import annotations

import asyncio
import sys
from urllib.parse import urlparse

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from app.core.database_url import normalize_async_database_url


def _safe_target(url: str) -> str:
    u = url.replace("postgresql+asyncpg://", "postgresql://", 1)
    p = urlparse(u)
    host = p.hostname or "?"
    port = f":{p.port}" if p.port else ""
    db = (p.path or "/").lstrip("/") or "postgres"
    return f"{host}{port}/{db}"


async def main() -> int:
    raw = sys.argv[1] if len(sys.argv) > 1 else settings.database_url
    if "YOUR_PASSWORD" in raw or "<redacted>" in raw:
        print(
            "Set DATABASE_URL in .env to a real password (not YOUR_PASSWORD or <redacted>).",
            file=sys.stderr,
        )
        return 2
    url = normalize_async_database_url(raw)
    engine = create_async_engine(url, echo=False, pool_pre_ping=True)
    print(f"Connecting to {_safe_target(url)} ...")
    try:
        async with engine.connect() as conn:
            one = (await conn.execute(text("SELECT 1"))).scalar_one()
            ver = (await conn.execute(text("SELECT version()"))).scalar_one()
        print(f"OK: SELECT 1 = {one}")
        print((ver[:100] + "…") if len(ver) > 100 else ver)
        return 0
    except Exception as exc:  # noqa: BLE001
        print(exc, file=sys.stderr)
        return 1
    finally:
        await engine.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
