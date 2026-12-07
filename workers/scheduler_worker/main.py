"""
Worker process: scheduler_worker
Status: IMPLEMENTED (phase 1). Each tick (FOR UPDATE SKIP LOCKED, safe with several schedulers):
  1. retrying tasks whose next_attempt_at is due -> attempt+1 -> queued -> enqueue
  2. running tasks whose lease expired (worker died) -> task.lease_expired event -> retrying (worker_lost) if
     attempts remain, else failed
  3. pending/queued tasks that may have missed the stream (Redis outage at submit) -> (queued) + re-enqueue
Cron-style schedules (task_scheduler) are phase 2.
Tests: tests/integration/test_recovery.py
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from redis.exceptions import RedisError
from sqlalchemy import or_, select

from app.contracts.tasks import TaskState
from app.core import event_management
from app.orchestration.execution_state_manager import transition
from app.orchestration.retry_manager import decide as retry_decide
from app.storage.models import TaskRun
from app.tools.tool_registry import get_tool
from workers.common import WorkerContext, heartbeat, install_stop_signals, make_context

log = logging.getLogger("uip.scheduler")


async def tick(ctx: WorkerContext) -> dict:
    now = datetime.now(timezone.utc)
    to_enqueue: list[tuple[str, int]] = []
    stats = {"requeued_retries": 0, "lease_expired": 0, "reenqueued": 0}
    async with ctx.sm() as db:
        due = (await db.execute(select(TaskRun).where(TaskRun.state == "retrying", TaskRun.next_attempt_at <= now)
                                .with_for_update(skip_locked=True).limit(100))).scalars().all()
        for t in due:
            t.attempt += 1
            await transition(db, t, TaskState.QUEUED, actor="scheduler", next_attempt_at=None)
            to_enqueue.append((str(t.id), t.attempt))
            stats["requeued_retries"] += 1
        stale = (await db.execute(select(TaskRun).where(TaskRun.state == "running", TaskRun.lease_expires_at < now)
                                  .with_for_update(skip_locked=True).limit(100))).scalars().all()
        for t in stale:
            await event_management.record_task_event(db, t, "task.lease_expired", actor="scheduler",
                                                     payload={"lease_owner": t.lease_owner})
            try:
                policy = (await get_tool(db, t.tool_id)).retry
            except Exception:  # noqa: BLE001 - unknown/removed tool: no retry
                policy = {}
            if retry_decide(policy, "worker_lost", t.attempt, t.max_attempts):
                await transition(db, t, TaskState.RETRYING, actor="scheduler", lease_owner=None, lease_expires_at=None,
                                 next_attempt_at=now, error_code="worker_lost", error_message="worker lease expired")
            else:
                await transition(db, t, TaskState.FAILED, actor="scheduler", error_code="worker_lost",
                                 error_message="worker lease expired; not retried (attempts exhausted or worker_lost not in retry_on)")
            stats["lease_expired"] += 1
        cutoff = now - timedelta(seconds=ctx.settings.pending_requeue_seconds)
        lost = (await db.execute(select(TaskRun).where(or_(
            (TaskRun.state == "pending") & (TaskRun.created_at < cutoff),
            (TaskRun.state == "queued") & (TaskRun.queued_at < cutoff))).with_for_update(skip_locked=True).limit(100))).scalars().all()
        for t in lost:
            if t.state == "pending":
                await transition(db, t, TaskState.QUEUED, actor="scheduler")
            else:
                t.queued_at = now
            to_enqueue.append((str(t.id), t.attempt))
            stats["reenqueued"] += 1
        await db.commit()
    for tid, attempt in to_enqueue:
        await ctx.queue.enqueue(tid, attempt)
    return stats


async def main() -> None:
    ctx = make_context("scheduler")
    stop = asyncio.Event()
    install_stop_signals(stop)
    while not stop.is_set():
        try:
            await ctx.queue.ensure_group()
            await heartbeat(ctx)
            await tick(ctx)
        except (RedisError, OSError) as e:
            log.warning("scheduler tick failed (%s)", type(e).__name__)
        try:
            await asyncio.wait_for(stop.wait(), ctx.settings.scheduler_interval_seconds)
        except asyncio.TimeoutError:
            pass
    await ctx.close()


if __name__ == "__main__":
    asyncio.run(main())
