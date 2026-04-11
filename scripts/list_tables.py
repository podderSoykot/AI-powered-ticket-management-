"""List tables in the database from ``DATABASE_URL``. Run: ``python scripts/list_tables.py``"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlalchemy import text

from app.db.session import engine


async def main() -> int:
    q = text(
        """
        SELECT table_schema, table_name
        FROM information_schema.tables
        WHERE table_type = 'BASE TABLE'
          AND table_schema NOT IN ('pg_catalog', 'information_schema')
        ORDER BY table_schema, table_name
        """
    )
    try:
        async with engine.connect() as conn:
            rows = (await conn.execute(q)).fetchall()
        for schema, name in rows:
            print(f"{schema}.{name}")
        print(f"Total: {len(rows)}")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(exc, file=sys.stderr)
        return 1
    finally:
        await engine.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
