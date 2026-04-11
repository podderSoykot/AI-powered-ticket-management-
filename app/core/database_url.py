"""Normalize Postgres URLs for SQLAlchemy + asyncpg (dashboard / Aiven / Supabase)."""


def is_postgres_backend(raw: str) -> bool:
    if "sqlite" in raw.lower():
        return False
    return normalize_async_database_url(raw).startswith("postgresql+asyncpg")


def normalize_async_database_url(raw: str) -> str:
    u = raw.strip()
    if not u:
        return u
    if u.upper().startswith("DATABASE_URL="):
        u = u.split("=", 1)[1].strip()

    if u.startswith("postgres://") and not u.startswith("postgresql"):
        u = "postgresql+asyncpg://" + u[len("postgres://") :]
    elif u.startswith("postgresql://") and not u.startswith("postgresql+asyncpg://"):
        u = "postgresql+asyncpg://" + u[len("postgresql://") :]

    # asyncpg uses ``ssl=`` query args, not libpq ``sslmode=``
    u = u.replace("sslmode=require", "ssl=require")
    u = u.replace("sslmode=verify-full", "ssl=require")

    low = u.lower()
    if "supabase.co" in low and "ssl=" not in low and "sslmode=" not in low:
        u += "&ssl=require" if "?" in u else "?ssl=require"
    if "aivencloud.com" in low and "ssl=" not in low and "sslmode=" not in low:
        u += "&ssl=require" if "?" in u else "?ssl=require"

    return u
