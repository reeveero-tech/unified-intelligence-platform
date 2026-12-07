"""
Shared worker bootstrap (NEW in phase 1): settings, logging/redaction, engine, sessionmaker, Redis, queue,
heartbeat key `uip:workers:<id>` (TTL 15s) and graceful SIGTERM/SIGINT handling.
Tests: tests/integration/test_recovery.py
"""
from __future__ import annotations

import asyncio
import os
import signal
import socket
from dataclasses import dataclass

from app.core.config_manager import Settings, load_settings
from app.monitoring.application_logging import configure_logging, register_secret
from app.orchestration.task_queue_manager import TaskQueue, make_redis
from app.storage.database import make_engine, make_sessionmaker


@dataclass
class WorkerContext:
    settings: Settings
    engine: object
    sm: object
    redis: object
    queue: TaskQueue
    worker_id: str

    async def close(self) -> None:
        await self.redis.aclose()
        await self.engine.dispose()


def make_context(kind: str, settings: Settings | None = None) -> WorkerContext:
    s = settings or load_settings()
    configure_logging()
    for v in (s.master_key, s.database_url, s.redis_url):
        register_secret(v.get_secret_value())
    engine = make_engine(s.sqlalchemy_url)
    redis = make_redis(s.redis_url.get_secret_value())
    return WorkerContext(s, engine, make_sessionmaker(engine), redis, TaskQueue(redis, s.stream_name, s.consumer_group),
                         f"{kind}-{socket.gethostname()}-{os.getpid()}")


async def heartbeat(ctx: WorkerContext) -> None:
    try:
        await ctx.redis.set(f"uip:workers:{ctx.worker_id}", "alive", ex=15)
    except Exception:  # noqa: BLE001 - redis outage handled by the main loop
        pass


def install_stop_signals(stop: asyncio.Event) -> None:
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
