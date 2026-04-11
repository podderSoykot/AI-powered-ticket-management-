import json
from typing import Any

from redis.asyncio import Redis

from app.core.config import settings

redis_client = Redis.from_url(settings.redis_url, decode_responses=True)


async def get_json(key: str) -> Any | None:
    value = await redis_client.get(key)
    if value is None:
        return None
    return json.loads(value)


async def set_json(key: str, data: Any, ttl_seconds: int = 60) -> None:
    await redis_client.set(key, json.dumps(data), ex=ttl_seconds)


async def delete_key(key: str) -> None:
    await redis_client.delete(key)


async def get_json_safe(key: str) -> Any | None:
    """Like get_json but returns None if Redis is unavailable."""
    try:
        return await get_json(key)
    except Exception:
        return None


async def set_json_safe(key: str, data: Any, ttl_seconds: int = 60) -> bool:
    """Returns False if Redis write failed (caller may ignore idempotency cache)."""
    try:
        await set_json(key, data, ttl_seconds=ttl_seconds)
        return True
    except Exception:
        return False
