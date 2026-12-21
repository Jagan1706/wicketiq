"""Redis-backed Pub/Sub, rate limiting, and caching with in-memory fallback."""

import asyncio
import json
import time
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from typing import Any

import redis.asyncio as aioredis

from app.core.config import get_settings
from app.core.logging import logger

settings = get_settings()


class RealtimeBus:
    """Unified Pub/Sub, rate limiter, and cache over Redis or local memory."""

    def __init__(self) -> None:
        self._redis: aioredis.Redis | None = None
        self._redis_available = False
        self._local_subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)
        self._rate_windows: dict[str, deque[float]] = defaultdict(deque)
        self._cache: dict[str, tuple[float, str]] = {}
        self._listener_tasks: dict[str, asyncio.Task[None]] = {}

    async def startup(self) -> None:
        """Attempt Redis connection; fall back gracefully to in-memory mode."""
        try:
            client = aioredis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=1.5,
            )
            await client.ping()
            self._redis = client
            self._redis_available = True
            logger.info("realtime_bus_connected", backend="redis", url=settings.redis_url)
        except Exception as exc:
            self._redis = None
            self._redis_available = False
            logger.warning("realtime_bus_fallback_memory", reason=str(exc))

    async def shutdown(self) -> None:
        """Cleanly close Redis connections and listener tasks."""
        for task in self._listener_tasks.values():
            task.cancel()
        self._listener_tasks.clear()
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None

    @property
    def is_redis_connected(self) -> bool:
        return self._redis_available and self._redis is not None

    async def publish(self, channel: str, payload: dict[str, Any]) -> None:
        """Publish an event to all subscribers (across instances if Redis is up)."""
        if self.is_redis_connected and self._redis is not None:
            try:
                await self._redis.publish(channel, json.dumps(payload, default=str))
                return
            except Exception as exc:
                logger.warning("redis_publish_failed_fallback", error=str(exc))

        for queue in list(self._local_subscribers.get(channel, ())):
            await queue.put(payload)

    def subscribe_local(self, channel: str) -> asyncio.Queue[dict[str, Any]]:
        """Register a local subscriber queue for a channel."""
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._local_subscribers[channel].add(queue)
        if self.is_redis_connected and channel not in self._listener_tasks:
            self._listener_tasks[channel] = asyncio.create_task(
                self._redis_channel_pump(channel)
            )
        return queue

    def unsubscribe_local(self, channel: str, queue: asyncio.Queue[dict[str, Any]]) -> None:
        """Remove a local subscriber queue."""
        subs = self._local_subscribers.get(channel)
        if subs and queue in subs:
            subs.remove(queue)

    async def _redis_channel_pump(self, channel: str) -> None:
        """Forward Redis Pub/Sub messages to local subscriber queues."""
        if self._redis is None:
            return
        pubsub = self._redis.pubsub()
        await pubsub.subscribe(channel)
        try:
            async for message in pubsub.listen():
                if message.get("type") == "message":
                    data = json.loads(message["data"])
                    for queue in list(self._local_subscribers.get(channel, ())):
                        await queue.put(data)
        except asyncio.CancelledError:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()

    async def check_rate_limit(self, key: str, limit: int, window_seconds: int) -> bool:
        """Sliding-window rate limiter. Returns True if allowed, False if exceeded."""
        now = time.monotonic()
        if self.is_redis_connected and self._redis is not None:
            try:
                pipe = self._redis.pipeline()
                pipe.zremrangebyscore(key, 0, now - window_seconds)
                pipe.zadd(key, {f"{now}": now})
                pipe.zcard(key)
                pipe.expire(key, window_seconds + 1)
                results = await pipe.execute()
                count = int(results[2])
                return count <= limit
            except Exception:
                pass

        window = self._rate_windows[key]
        cutoff = now - window_seconds
        while window and window[0] < cutoff:
            window.popleft()
        if len(window) >= limit:
            return False
        window.append(now)
        return True

    async def get_cached(self, key: str) -> Any | None:
        """Fetch JSON value from cache if present and unexpired."""
        if self.is_redis_connected and self._redis is not None:
            try:
                val = await self._redis.get(key)
                return json.loads(val) if val else None
            except Exception:
                pass

        entry = self._cache.get(key)
        if not entry:
            return None
        expires_at, raw = entry
        if time.monotonic() > expires_at:
            self._cache.pop(key, None)
            return None
        return json.loads(raw)

    async def set_cached(self, key: str, value: Any, ttl_seconds: int = 30) -> None:
        """Store JSON value in cache with TTL."""
        raw = json.dumps(value, default=str)
        if self.is_redis_connected and self._redis is not None:
            try:
                await self._redis.set(key, raw, ex=ttl_seconds)
                return
            except Exception:
                pass
        self._cache[key] = (time.monotonic() + ttl_seconds, raw)


realtime_bus = RealtimeBus()
