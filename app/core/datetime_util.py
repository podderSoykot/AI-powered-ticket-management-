from datetime import datetime, timezone


def to_naive_utc(dt: datetime) -> datetime:
    """Normalize for TIMESTAMP WITHOUT TIME ZONE: UTC instant, no tzinfo (asyncpg/SQLAlchemy)."""
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(timezone.utc).replace(tzinfo=None)
