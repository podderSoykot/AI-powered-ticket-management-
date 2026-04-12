import asyncio
import json
from typing import Any

from redis.asyncio import Redis

from app.core.config import settings

redis_client = Redis.from_url(
    settings.redis_url,
    decode_responses=True,
    socket_connect_timeout=settings.redis_socket_connect_timeout,
    socket_timeout=settings.redis_socket_timeout,
)


async def get_json(key: str) -> Any | None:
    value = await redis_client.get(key)
    if value is None:
        return None
    return json.loads(value)


async def set_json(key: str, data: Any, ttl_seconds: int = 60) -> None:
    await redis_client.set(key, json.dumps(data), ex=ttl_seconds)


async def delete_key(key: str) -> None:
    try:
        await redis_client.delete(key)
    except Exception:
        return


async def delete_keys_match(match: str) -> int:
    """Delete all keys matching a Redis glob (e.g. ``tickets:list:*``). SCAN-based; safe for large keyspaces."""
    deleted = 0
    try:
        async for key in redis_client.scan_iter(match=match, count=64):
            try:
                deleted += int(await redis_client.delete(key))
            except Exception:
                pass
    except Exception:
        return deleted
    return deleted


async def invalidate_transport_search_cache() -> None:
    """Trip search responses cache under ``trips:search:*`` — call after seat/trip/availability changes."""
    await delete_keys_match("trips:search:*")


async def get_json_safe(key: str) -> Any | None:
    """Like get_json but returns None if Redis is unavailable or too slow."""
    try:
        return await asyncio.wait_for(
            get_json(key), timeout=settings.redis_command_timeout
        )
    except (asyncio.TimeoutError, Exception):
        return None


async def set_json_safe(key: str, data: Any, ttl_seconds: int = 60) -> bool:
    """Returns False if Redis write failed (caller may ignore idempotency cache)."""
    try:
        await asyncio.wait_for(
            set_json(key, data, ttl_seconds=ttl_seconds),
            timeout=settings.redis_command_timeout,
        )
        return True
    except (asyncio.TimeoutError, Exception):
        return False
