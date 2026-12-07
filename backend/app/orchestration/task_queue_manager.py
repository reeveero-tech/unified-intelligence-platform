"""
Component: TaskQueueManager (orchestration/task_queue_manager)
Status: IMPLEMENTED (phase 1).
Redis Streams queue with a consumer group. Messages carry only {task_id, attempt}; PostgreSQL is the source of
truth, so duplicates are harmless (worker re-checks state under row lock) and a lost message is recovered by the
scheduler re-enqueueing stale pending/queued tasks. Messages are ACKed only after the attempt is persisted;
orphaned (unacked) messages are reclaimed with XAUTOCLAIM.
Connection handling: redis-py Retry with exponential backoff on ConnectionError/TimeoutError + health checks.
Tests: tests/integration/test_connectivity.py, tests/integration/test_recovery.py
"""
from __future__ import annotations

from redis.asyncio import Redis
from redis.backoff import ExponentialBackoff
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import ResponseError
from redis.exceptions import TimeoutError as RedisTimeoutError
from redis.asyncio.retry import Retry


def make_redis(url: str) -> Redis:
    return Redis.from_url(url, decode_responses=True, health_check_interval=10, socket_connect_timeout=5,
                          retry=Retry(ExponentialBackoff(cap=5, base=0.2), 6),
                          retry_on_error=[RedisConnectionError, RedisTimeoutError])


class TaskQueue:
    def __init__(self, redis: Redis, stream: str, group: str) -> None:
        self.redis, self.stream, self.group = redis, stream, group

    async def ensure_group(self) -> None:
        try:
            await self.redis.xgroup_create(self.stream, self.group, id="0", mkstream=True)
        except ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise

    async def enqueue(self, task_id: str, attempt: int) -> str:
        return await self.redis.xadd(self.stream, {"task_id": task_id, "attempt": str(attempt)})

    async def read(self, consumer: str, block_ms: int = 2000) -> list[tuple[str, dict]]:
        res = await self.redis.xreadgroup(self.group, consumer, {self.stream: ">"}, count=1, block=block_ms)
        return [(mid, fields) for _, msgs in res for mid, fields in msgs]

    async def reclaim(self, consumer: str, min_idle_ms: int) -> list[tuple[str, dict]]:
        res = await self.redis.xautoclaim(self.stream, self.group, consumer, min_idle_time=min_idle_ms, start_id="0-0", count=10)
        return [(mid, f) for mid, f in res[1] if f]

    async def ack(self, message_id: str) -> None:
        await self.redis.xack(self.stream, self.group, message_id)
