"""Lightweight DDL for DBs created before newer columns existed (create_all does not ALTER)."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import settings


async def ensure_buses_registration_columns(conn: AsyncConnection) -> None:
    if "postgresql" not in settings.database_url.lower():
        return
    await conn.execute(
        text(
            "ALTER TABLE buses ADD COLUMN IF NOT EXISTS bus_number VARCHAR(64) NOT NULL DEFAULT ''"
        )
    )
    await conn.execute(
        text(
            "ALTER TABLE buses ADD COLUMN IF NOT EXISTS license_number VARCHAR(64) NOT NULL DEFAULT ''"
        )
    )


async def ensure_transport_bookings_segment_columns(conn: AsyncConnection) -> None:
    """Add optional boarding/alight columns for stop-to-stop bookings (older DBs)."""
    url = settings.database_url.lower()
    if "postgresql" in url:
        await conn.execute(
            text(
                "ALTER TABLE transport_bookings ADD COLUMN IF NOT EXISTS boarding_stop VARCHAR(255)"
            )
        )
        await conn.execute(
            text(
                "ALTER TABLE transport_bookings ADD COLUMN IF NOT EXISTS alight_stop VARCHAR(255)"
            )
        )
        return
    if "sqlite" in url:
        r = await conn.execute(text("PRAGMA table_info(transport_bookings)"))
        cols = {row[1] for row in r.fetchall()}
        if "boarding_stop" not in cols:
            await conn.execute(
                text("ALTER TABLE transport_bookings ADD COLUMN boarding_stop VARCHAR(255)")
            )
        if "alight_stop" not in cols:
            await conn.execute(
                text("ALTER TABLE transport_bookings ADD COLUMN alight_stop VARCHAR(255)")
            )
