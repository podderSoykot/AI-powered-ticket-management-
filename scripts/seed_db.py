"""Apply schema then insert demo *data* into ``DATABASE_URL`` (idempotent).

Run from repository root::

    python scripts/seed_db.py

Steps:

1. Same schema step as ``migrate_db.py`` (tables + ``ensure_*`` patches).
2. Bootstrap admin from ``BOOTSTRAP_ADMIN_*`` in ``.env`` (if set).
3. If the DB has no buses yet: one demo bus, route, trip, and seat rows.
4. If no ``seed.customer@example.com`` user: demo customer + one sample ticket.

To copy an *existing* Postgres database into Aiven instead, use ``pg_dump`` / ``pg_restore``
with your old and new connection strings (not covered by this script).

"""

from __future__ import annotations

import asyncio
import importlib.util
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlalchemy import func, select

from app.core.security import get_password_hash
from app.db.bootstrap_admin import ensure_bootstrap_admin
from app.db.session import SessionLocal
from app.features.tickets.model import Ticket
from app.features.transport.models import Bus, Route, Trip
from app.features.transport.service import ensure_trip_seats
from app.features.users.model import User


def _load_migrate():
    path = Path(__file__).resolve().parent / "migrate_db.py"
    spec = importlib.util.spec_from_file_location("_migrate_db", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


async def seed_demo_data() -> None:
    await ensure_bootstrap_admin()

    async with SessionLocal() as db:
        # --- Demo customer + sample ticket ---
        seed_email = "seed.customer@example.com"
        row = await db.execute(select(User).where(User.email == seed_email))
        customer = row.scalar_one_or_none()
        if customer is None:
            customer = User(
                email=seed_email,
                full_name="Demo Customer",
                role="customer",
                hashed_password=get_password_hash("DemoCustomer123"),
            )
            db.add(customer)
            await db.flush()

        n_sample_tickets = await db.scalar(
            select(func.count(Ticket.id)).where(Ticket.title == "Sample support ticket")
        )
        if not n_sample_tickets:
            db.add(
                Ticket(
                    title="Sample support ticket",
                    description="This is seeded demo data. You can delete or edit it from the app.",
                    status="open",
                    priority="medium",
                    category="general",
                    created_by=customer.id,
                )
            )

        # --- Transport demo (only when no buses yet) ---
        n_buses = await db.scalar(select(func.count()).select_from(Bus))
        if (n_buses or 0) == 0:
            bus = Bus(
                name="Demo Express",
                bus_number="DEMO-01",
                license_number="DEMO-LICENSE-01",
                bus_type="ac",
                total_seats=40,
            )
            db.add(bus)
            await db.flush()

            route = Route(
                origin="Dhaka",
                destination="Chittagong",
                stops=["Comilla", "Feni"],
            )
            db.add(route)
            await db.flush()

            depart = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
            arrive = depart + timedelta(hours=8)
            trip = Trip(
                bus_id=bus.id,
                route_id=route.id,
                departs_at=depart,
                arrives_at=arrive,
                ticket_price=1200.00,
            )
            db.add(trip)
            await db.flush()
            await ensure_trip_seats(db, trip, bus.total_seats)

        await db.commit()


async def main() -> int:
    mod = _load_migrate()
    try:
        await mod.migrate()
        await seed_demo_data()
        print("Seed finished: schema OK + demo data inserted (skipped rows that already existed).")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"Seed failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    from app.db.session import engine

    async def _run() -> int:
        code = await main()
        await engine.dispose()
        return code

    raise SystemExit(asyncio.run(_run()))
