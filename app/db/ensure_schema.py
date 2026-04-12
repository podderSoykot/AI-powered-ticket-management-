"""Lightweight DDL for DBs created before newer columns existed (create_all does not ALTER)."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import settings
from app.core.database_url import is_postgres_backend


async def ensure_buses_registration_columns(conn: AsyncConnection) -> None:
    if not is_postgres_backend(settings.database_url):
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
    if is_postgres_backend(settings.database_url):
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


async def ensure_transport_bookings_agent_columns(conn: AsyncConnection) -> None:
    """Agent sale attribution + commission (older DBs)."""
    url = settings.database_url.lower()
    if is_postgres_backend(settings.database_url):
        await conn.execute(
            text(
                "ALTER TABLE transport_bookings ADD COLUMN IF NOT EXISTS sold_by_user_id INTEGER"
            )
        )
        await conn.execute(
            text(
                "ALTER TABLE transport_bookings ADD COLUMN IF NOT EXISTS agent_commission_bdt NUMERIC(12,2)"
            )
        )
        return
    if "sqlite" in url:
        r = await conn.execute(text("PRAGMA table_info(transport_bookings)"))
        cols = {row[1] for row in r.fetchall()}
        if "sold_by_user_id" not in cols:
            await conn.execute(
                text("ALTER TABLE transport_bookings ADD COLUMN sold_by_user_id INTEGER")
            )
        if "agent_commission_bdt" not in cols:
            await conn.execute(
                text(
                    "ALTER TABLE transport_bookings ADD COLUMN agent_commission_bdt NUMERIC(12,2)"
                )
            )


async def ensure_users_avatar_url_column(conn: AsyncConnection) -> None:
    """Profile photo URL for any user (customers + staff); served under /media/user-avatars/…"""
    url = settings.database_url.lower()
    if is_postgres_backend(settings.database_url):
        await conn.execute(
            text("ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar_url VARCHAR(2048)")
        )
        return
    if "sqlite" in url:
        r = await conn.execute(text("PRAGMA table_info(users)"))
        cols = {row[1] for row in r.fetchall()}
        if "avatar_url" not in cols:
            await conn.execute(text("ALTER TABLE users ADD COLUMN avatar_url VARCHAR(2048)"))


async def ensure_tickets_ai_columns(conn: AsyncConnection) -> None:
    """AI classification fields on support tickets (older DBs)."""
    url = settings.database_url.lower()
    if is_postgres_backend(settings.database_url):
        await conn.execute(text("ALTER TABLE tickets ADD COLUMN IF NOT EXISTS ai_labels JSONB"))
        await conn.execute(
            text("ALTER TABLE tickets ADD COLUMN IF NOT EXISTS ai_sentiment VARCHAR(30)")
        )
        await conn.execute(
            text(
                "ALTER TABLE tickets ADD COLUMN IF NOT EXISTS routing_department VARCHAR(50)"
            )
        )
        await conn.execute(text("ALTER TABLE tickets ADD COLUMN IF NOT EXISTS ai_entities JSONB"))
        await conn.execute(
            text("ALTER TABLE tickets ADD COLUMN IF NOT EXISTS ai_confidence DOUBLE PRECISION")
        )
        await conn.execute(
            text("ALTER TABLE tickets ADD COLUMN IF NOT EXISTS ai_model_used VARCHAR(120)")
        )
        await conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_tickets_routing_department ON tickets (routing_department)"
            )
        )
        return
    if "sqlite" in url:
        r = await conn.execute(text("PRAGMA table_info(tickets)"))
        cols = {row[1] for row in r.fetchall()}
        if "ai_labels" not in cols:
            await conn.execute(text("ALTER TABLE tickets ADD COLUMN ai_labels TEXT"))
        if "ai_sentiment" not in cols:
            await conn.execute(text("ALTER TABLE tickets ADD COLUMN ai_sentiment VARCHAR(30)"))
        if "routing_department" not in cols:
            await conn.execute(
                text("ALTER TABLE tickets ADD COLUMN routing_department VARCHAR(50)")
            )
        if "ai_entities" not in cols:
            await conn.execute(text("ALTER TABLE tickets ADD COLUMN ai_entities TEXT"))
        if "ai_confidence" not in cols:
            await conn.execute(text("ALTER TABLE tickets ADD COLUMN ai_confidence FLOAT"))
        if "ai_model_used" not in cols:
            await conn.execute(text("ALTER TABLE tickets ADD COLUMN ai_model_used VARCHAR(120)"))


async def ensure_perf_indexes(conn: AsyncConnection) -> None:
    """Idempotent indexes for common filters, sorts, and joins (list/search/bookings)."""
    url = settings.database_url.lower()
    if is_postgres_backend(settings.database_url):
        stmts = [
            "CREATE INDEX IF NOT EXISTS ix_trip_seats_trip_id_status ON trip_seats (trip_id, status)",
            "CREATE INDEX IF NOT EXISTS ix_tickets_created_at ON tickets (created_at DESC)",
            "CREATE INDEX IF NOT EXISTS ix_tickets_status ON tickets (status)",
            "CREATE INDEX IF NOT EXISTS ix_tickets_created_by ON tickets (created_by)",
            "CREATE INDEX IF NOT EXISTS ix_transport_bookings_user_id ON transport_bookings (user_id)",
            "CREATE INDEX IF NOT EXISTS ix_transport_bookings_trip_id ON transport_bookings (trip_id)",
            "CREATE INDEX IF NOT EXISTS ix_transport_bookings_created_at ON transport_bookings (created_at DESC)",
            "CREATE INDEX IF NOT EXISTS ix_booking_lines_passenger_email_lower ON booking_lines ((lower(passenger_email)))",
            "CREATE INDEX IF NOT EXISTS ix_users_role ON users (role)",
        ]
        for s in stmts:
            await conn.execute(text(s))
        return
    if "sqlite" in url:
        for s in (
            "CREATE INDEX IF NOT EXISTS ix_trip_seats_trip_id_status ON trip_seats (trip_id, status)",
            "CREATE INDEX IF NOT EXISTS ix_tickets_created_at ON tickets (created_at)",
            "CREATE INDEX IF NOT EXISTS ix_tickets_status ON tickets (status)",
            "CREATE INDEX IF NOT EXISTS ix_tickets_created_by ON tickets (created_by)",
            "CREATE INDEX IF NOT EXISTS ix_transport_bookings_user_id ON transport_bookings (user_id)",
            "CREATE INDEX IF NOT EXISTS ix_transport_bookings_trip_id ON transport_bookings (trip_id)",
            "CREATE INDEX IF NOT EXISTS ix_transport_bookings_created_at ON transport_bookings (created_at)",
            "CREATE INDEX IF NOT EXISTS ix_booking_lines_passenger_email ON booking_lines (passenger_email)",
            "CREATE INDEX IF NOT EXISTS ix_users_role ON users (role)",
        ):
            await conn.execute(text(s))
