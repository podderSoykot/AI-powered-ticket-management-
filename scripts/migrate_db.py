"""Apply schema to the database configured in ``DATABASE_URL`` (same as API startup).

Run from repository root::

    python scripts/migrate_db.py

Creates tables with SQLAlchemy ``create_all``, runs ``ensure_*`` DDL patches, then optional
bootstrap admin (``BOOTSTRAP_ADMIN_*`` in ``.env``).
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

# Repo root on sys.path when launched as ``python scripts/migrate_db.py``
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app.db.base import Base
from app.db.bootstrap_admin import ensure_bootstrap_admin
from app.db.ensure_schema import (
    ensure_buses_registration_columns,
    ensure_perf_indexes,
    ensure_tickets_ai_columns,
    ensure_transport_bookings_agent_columns,
    ensure_transport_bookings_segment_columns,
    ensure_users_avatar_url_column,
)
from app.db.session import engine

# Register models on metadata
from app.features.tickets import model as _ticket_model  # noqa: F401
from app.features.transport import models as _transport_models  # noqa: F401
from app.features.users import model as _user_model  # noqa: F401


async def migrate() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await ensure_buses_registration_columns(conn)
        await ensure_transport_bookings_segment_columns(conn)
        await ensure_transport_bookings_agent_columns(conn)
        await ensure_tickets_ai_columns(conn)
        await ensure_users_avatar_url_column(conn)
        await ensure_perf_indexes(conn)
    await ensure_bootstrap_admin()


async def main() -> int:
    try:
        await migrate()
        print("Migration finished: tables + schema patches applied.")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"Migration failed: {exc}", file=sys.stderr)
        return 1
    finally:
        await engine.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
