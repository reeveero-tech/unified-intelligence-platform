"""
Component: EventManagement (core/event_management)
Status: IMPLEMENTED (phase 1): task events persisted in task_events (durable) and best-effort published on
Redis pub/sub channel `uip:events` (non-durable notification only; UI polls the DB-backed API).
Tests: tests/integration/test_e2e.py (events recorded for every transition)
"""
from __future__ import annotations

import json
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts.events import EVENT_TYPES
from app.storage.models import TaskEvent, TaskRun

log = logging.getLogger("uip.events")
CHANNEL = "uip:events"


async def record_task_event(session: AsyncSession, task: TaskRun, type_: str, *, from_state: str | None = None,
                            to_state: str | None = None, actor: str | None = None, payload: dict | None = None) -> TaskEvent:
    if type_ not in EVENT_TYPES:
        raise ValueError(f"unknown event type {type_}")
    ev = TaskEvent(task_id=task.id, type=type_, from_state=from_state, to_state=to_state, attempt=task.attempt,
                   actor=actor, payload=payload or {})
    session.add(ev)
    await session.flush()
    return ev


async def publish(redis, message: dict) -> None:
    try:
        await redis.publish(CHANNEL, json.dumps(message, default=str))
    except Exception as e:  # noqa: BLE001 - notification is best effort; DB already holds the event
        log.warning("event publish failed: %s", type(e).__name__)
