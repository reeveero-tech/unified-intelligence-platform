"""
Worker process: tool_worker
Status: IMPLEMENTED (phase 1).
Loop: XAUTOCLAIM orphaned messages -> XREADGROUP -> handle_message -> XACK (only after the outcome is committed).
handle_message:
  1. lock task row (FOR UPDATE); skip terminal / not-queued / leased-by-other tasks (duplicates are harmless)
  2. cancel_requested -> cancelled; otherwise queued -> running with a lease (owner + expiry)
  3. resolve tool via ToolRegistry, secrets via SecretsManager (env only, never persisted)
  4. ToolExecutionManager: isolation + network policy -> CliAdapter -> runtime driver -> ResultEnvelope
     (a background heartbeat extends the lease and polls cancel_requested every second)
  5. re-lock row; if the lease was lost (scheduler recovered it) the outcome is discarded
  6. store raw result + provenance + entities, then succeeded / retrying / failed / timed_out / cancelled
A crash at any point leaves the task `running` with an expiring lease; scheduler_worker turns it into a retry
(error_code worker_lost) - no task is lost (tests/integration/test_recovery.py).
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timedelta, timezone

from redis.exceptions import RedisError

from app.contracts.tasks import TERMINAL_STATES, TaskEnvelope, TaskState
from app.core import event_management
from app.data.ingestion import store_result
from app.orchestration.execution_state_manager import transition
from app.orchestration.retry_manager import next_attempt_at, should_retry
from app.security import secrets_manager
from app.storage.artifacts import record_task_artifacts
from app.storage.models import TaskRun
from app.tools import tool_execution_manager
from app.tools.tool_registry import ToolNotFound, get_tool
from workers.common import WorkerContext, heartbeat, install_stop_signals, make_context

log = logging.getLogger("uip.tool_worker")


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def handle_message(ctx: WorkerContext, fields: dict) -> str:
    task_id = uuid.UUID(fields["task_id"])
    async with ctx.sm() as db:
        task = await db.get(TaskRun, task_id, with_for_update=True)
        if task is None or TaskState(task.state) in TERMINAL_STATES:
            return "skipped_terminal"
        if task.state != TaskState.QUEUED.value:
            return f"skipped_{task.state}"
        if task.cancel_requested:
            await transition(db, task, TaskState.CANCELLED, actor=ctx.worker_id, error_code="cancelled",
                             error_message="cancelled before start")
            await db.commit()
            return "cancelled"
        await transition(db, task, TaskState.RUNNING, actor=ctx.worker_id, lease_owner=ctx.worker_id,
                         lease_expires_at=_now() + timedelta(seconds=ctx.settings.lease_seconds))
        try:
            manifest = await get_tool(db, task.tool_id)
            secret_env = await secrets_manager.resolve(db, ctx.settings.master_key_bytes,
                                                       [s["name"] for s in manifest.data["secrets"]],
                                                       actor=ctx.worker_id, task_id=str(task.id))
        except (ToolNotFound, secrets_manager.SecretNotFound) as e:
            await transition(db, task, TaskState.FAILED, actor=ctx.worker_id, error_code="setup_failed",
                             error_message=f"{type(e).__name__}: {e}")
            await db.commit()
            return "failed_setup"
        env = TaskEnvelope(task_id=str(task.id), tool_id=task.tool_id, tool_version=task.tool_version, inputs=task.inputs,
                           attempt=task.attempt, timeout_seconds=task.timeout_seconds, project_id=str(task.project_id),
                           created_by=str(task.created_by), case_id=task.case_id and str(task.case_id),
                           investigation_id=task.investigation_id and str(task.investigation_id),
                           run_id=task.run_id and str(task.run_id), step_id=task.step_id,
                           secret_refs=[s["name"] for s in manifest.data["secrets"]])
        await db.commit()

    cancel_flag = asyncio.Event()

    async def keepalive() -> None:
        while True:
            await asyncio.sleep(1)
            async with ctx.sm() as db:
                t = await db.get(TaskRun, task_id, with_for_update=True)
                if t is None or t.state != "running" or t.lease_owner != ctx.worker_id:
                    cancel_flag.set()
                    return
                t.lease_expires_at = _now() + timedelta(seconds=ctx.settings.lease_seconds)
                if t.cancel_requested:
                    cancel_flag.set()
                await db.commit()
            await heartbeat(ctx)

    async def should_cancel() -> bool:
        return cancel_flag.is_set()

    ka = asyncio.create_task(keepalive())
    try:
        outcome, result = await tool_execution_manager.execute(ctx.settings, env, manifest, secret_env, should_cancel)
    finally:
        ka.cancel()

    async with ctx.sm() as db:
        task = await db.get(TaskRun, task_id, with_for_update=True)
        if task.state != "running" or task.lease_owner != ctx.worker_id:
            log.warning("lease lost for %s; outcome discarded", task_id)
            return "lease_lost"
        if outcome is not None:
            await store_result(db, task, manifest, outcome, result)
            await record_task_artifacts(db, task, outcome,
                                        ctx.settings.data_dir / "work" / str(task_id) / str(task.attempt),
                                        ctx.settings.artifact_retention_days,
                                        root=ctx.settings.effective_artifact_dir)
            await event_management.record_task_event(db, task, "task.result_stored", actor=ctx.worker_id,
                                                     payload={"raw_result_id": result.raw_result_id,
                                                              "provenance_id": result.provenance_id})
        err = result.error
        fields = {"result": result.to_dict(), "error_code": err and err.code, "error_message": err and err.message[:2000]}
        if result.status == "succeeded":
            await transition(db, task, TaskState.SUCCEEDED, actor=ctx.worker_id, **fields)
        elif result.status == "cancelled":
            await transition(db, task, TaskState.CANCELLED, actor=ctx.worker_id, **fields)
        elif should_retry(err.retryable, task.attempt, task.max_attempts):
            await transition(db, task, TaskState.RETRYING, actor=ctx.worker_id, lease_owner=None, lease_expires_at=None,
                             next_attempt_at=next_attempt_at(manifest.retry.get("backoff_seconds", 1), task.attempt),
                             payload={"reason": err.code}, **fields)
        else:
            final = TaskState.TIMED_OUT if result.status == "timed_out" else TaskState.FAILED
            await transition(db, task, final, actor=ctx.worker_id, **fields)
        await db.commit()
        await event_management.publish(ctx.redis, {"task_id": str(task_id), "state": task.state})
        return task.state


async def run_once(ctx: WorkerContext, block_ms: int = 1000) -> list[str]:
    """Process reclaimed + new messages once; returns outcomes (used by tests and by the loop)."""
    out = []
    msgs = await ctx.queue.reclaim(ctx.worker_id, min_idle_ms=ctx.settings.lease_seconds * 2000)
    msgs += await ctx.queue.read(ctx.worker_id, block_ms=block_ms)
    for mid, fields in msgs:
        out.append(await handle_message(ctx, fields))
        await ctx.queue.ack(mid)
    return out


async def main() -> None:
    ctx = make_context("tool-worker")
    stop = asyncio.Event()
    install_stop_signals(stop)
    backoff = 0.5
    while not stop.is_set():
        try:
            await ctx.queue.ensure_group()
            await heartbeat(ctx)
            await run_once(ctx)
            backoff = 0.5
        except (RedisError, OSError) as e:
            log.warning("queue unavailable (%s); retrying in %.1fs", type(e).__name__, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 15)
    await ctx.close()


if __name__ == "__main__":
    asyncio.run(main())
