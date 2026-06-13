"""
Redis client factory and cache/blacklist helpers.
Used for:
  - Token blacklisting (logout/revocation)
  - Rate limiting counters
  - Response caching
  - Storing email/reset tokens
"""
import json
from typing import Any, Optional

import redis.asyncio as aioredis
from redis.asyncio import Redis

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_redis_client: Optional[Redis] = None


async def get_redis() -> Redis:
    """Return (or create) the global async Redis client."""
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            socket_timeout=5,
            socket_connect_timeout=5,
            retry_on_timeout=True,
            health_check_interval=30,
        )
    return _redis_client


async def close_redis() -> None:
    global _redis_client
    if _redis_client:
        await _redis_client.aclose()
        _redis_client = None
        logger.info("redis_connection_closed")


# ─── Token blacklist ──────────────────────────────────────────────────────────

BLACKLIST_PREFIX = "blacklist:jti:"


async def blacklist_token(jti: str, ttl_seconds: int) -> None:
    """Add a token JTI to the blacklist with a TTL matching its expiry."""
    client = await get_redis()
    await client.setex(f"{BLACKLIST_PREFIX}{jti}", ttl_seconds, "1")
    logger.info("token_blacklisted", jti=jti)


async def is_token_blacklisted(jti: str) -> bool:
    """Return True if the token JTI has been revoked."""
    client = await get_redis()
    return await client.exists(f"{BLACKLIST_PREFIX}{jti}") == 1


# ─── Generic cache ───────────────────────────────────────────────────────────

async def cache_set(key: str, value: Any, ttl_seconds: int) -> None:
    client = await get_redis()
    serialized = json.dumps(value) if not isinstance(value, str) else value
    await client.setex(key, ttl_seconds, serialized)


async def cache_get(key: str) -> Optional[Any]:
    client = await get_redis()
    raw = await client.get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return raw


async def cache_delete(key: str) -> None:
    client = await get_redis()
    await client.delete(key)


async def cache_delete_pattern(pattern: str) -> None:
    client = await get_redis()
    keys = await client.keys(pattern)
    if keys:
        await client.delete(*keys)


# ─── Rate limiting ────────────────────────────────────────────────────────────

RATE_LIMIT_PREFIX = "ratelimit:"


async def check_rate_limit(
    identifier: str,
    max_requests: int,
    window_seconds: int,
) -> tuple[bool, int, int]:
    """
    Sliding-window rate limiter using Redis INCR + EXPIRE.

    Returns:
        (allowed, current_count, remaining)
    """
    client = await get_redis()
    key = f"{RATE_LIMIT_PREFIX}{identifier}"

    pipe = client.pipeline()
    pipe.incr(key)
    pipe.ttl(key)
    results = await pipe.execute()

    count: int = results[0]
    ttl: int = results[1]

    if ttl < 0:
        # Key was just created or has no expiry — set window
        await client.expire(key, window_seconds)

    allowed = count <= max_requests
    remaining = max(0, max_requests - count)
    return allowed, count, remaining


# ─── Health check ─────────────────────────────────────────────────────────────

async def redis_ping() -> bool:
    try:
        client = await get_redis()
        return await client.ping()
    except Exception as exc:
        logger.error("redis_ping_failed", error=str(exc))
        return False
