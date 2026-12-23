"""Rate limits kept in Redis, so they hold across every API and worker task
of one environment.

- DeepSeek publishes a concurrency limit: calls in flight at the same time.
- OpenAI publishes requests and tokens per minute.
- The API itself limits requests per client per minute (429).
"""

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from redis.asyncio import Redis


class LimitExceeded(Exception):
    def __init__(self, name: str, retry_after_seconds: int) -> None:
        super().__init__(f"{name} limit reached")
        self.name = name
        self.retry_after_seconds = retry_after_seconds


class RedisLimits:
    def __init__(self, redis: Redis, environment: str) -> None:
        self._redis = redis
        self._prefix = f"cloud-triage:{environment}:limit:"

    @asynccontextmanager
    async def concurrency(self, name: str, limit: int, lease_seconds: int = 180) -> AsyncIterator[None]:
        key = self._prefix + "inflight:" + name
        current = await self._redis.incr(key)
        # A crashed task must not hold a slot forever.
        await self._redis.expire(key, lease_seconds)
        if current > limit:
            await self._redis.decr(key)
            raise LimitExceeded(name, 5)
        try:
            yield
        finally:
            await self._redis.decr(key)

    async def per_minute(self, name: str, limit: int, amount: int = 1, client: str = "") -> None:
        window = int(time.time() // 60)
        key = f"{self._prefix}minute:{name}:{client}:{window}"
        current = await self._redis.incrby(key, amount)
        if current == amount:
            await self._redis.expire(key, 70)
        if current > limit:
            raise LimitExceeded(name, 60 - int(time.time() % 60))
