"""Print row counts and short samples for ``DATABASE_URL``. Run: ``python scripts/inspect_db_data.py``"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlalchemy import text

from app.db.session import engine


TABLES = [
    "users",
    "agent_profiles",
    "tickets",
    "buses",
    "routes",
    "trips",
    "trip_seats",
    "transport_bookings",
    "booking_lines",
    "agent_commission_payout_requests",
]


async def main() -> int:
    try:
        async with engine.connect() as conn:
            print("--- Row counts (public) ---")
            for t in TABLES:
                n = (await conn.execute(text(f"SELECT COUNT(*) FROM public.{t}"))).scalar_one()
                print(f"  {t}: {n}")

            print("\n--- users (id, email, role) ---")
            rows = (
                await conn.execute(
                    text("SELECT id, email, role FROM public.users ORDER BY id LIMIT 15")
                )
            ).fetchall()
            for r in rows:
                print(f"  {r[0]}\t{r[1]}\t{r[2]}")

            print("\n--- tickets (id, title, status, created_by) ---")
            rows = (
                await conn.execute(
                    text(
                        "SELECT id, LEFT(title, 50), status, created_by FROM public.tickets ORDER BY id LIMIT 10"
                    )
                )
            ).fetchall()
            for r in rows:
                print(f"  {r[0]}\t{r[1]!r}\t{r[2]}\t{r[3]}")

            print("\n--- buses / routes / trips (summary) ---")
            for label, q in [
                ("buses", "SELECT id, name, bus_number FROM public.buses ORDER BY id LIMIT 10"),
                ("routes", "SELECT id, origin, destination FROM public.routes ORDER BY id LIMIT 10"),
                ("trips", "SELECT id, bus_id, route_id, departs_at FROM public.trips ORDER BY id LIMIT 10"),
            ]:
                rows = (await conn.execute(text(q))).fetchall()
                print(f"  [{label}]")
                for r in rows:
                    print(f"    {r}")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(exc, file=sys.stderr)
        return 1
    finally:
        await engine.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
