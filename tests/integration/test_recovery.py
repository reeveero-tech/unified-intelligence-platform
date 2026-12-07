"""
Recovery: a real tool_worker subprocess is SIGKILLed mid-task; the scheduler detects the expired lease and the task
completes on a new worker. Also: submit while Redis is unreachable -> task persisted and re-enqueued later.
"""
import asyncio
import os
import signal
import subprocess
import sys
import uuid

from app.orchestration import orchestrator
from app.orchestration.task_queue_manager import TaskQueue, make_redis
from tests.integration.conftest import ROOT, detail, submit, worker_env
from workers.scheduler_worker.main import tick
from workers.service_worker.main import tick as service_tick
from workers.tool_worker.main import run_once


async def drain_until_terminal(client, analyst, worker, tid, rounds=30):
    """The shared test DB may hold queued tasks from other tests (re-enqueued by the scheduler); process until ours ends."""
    for _ in range(rounds):
        await run_once(worker, block_ms=300)
        d = await detail(client, analyst, tid)
        if d["task"]["state"] in ("succeeded", "failed", "cancelled", "timed_out"):
            return d
    return d


async def test_worker_crash_recovery(settings, client, analyst, worker):
    t = await submit(client, analyst, message="survivor", mode="sleep", seconds=4)
    proc = subprocess.Popen([sys.executable, "-m", "workers.tool_worker.main"], cwd=ROOT, env=worker_env(settings),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        for _ in range(100):
            await asyncio.sleep(0.1)
            if (await detail(client, analyst, t["id"]))["task"]["state"] == "running":
                break
        else:
            raise AssertionError("subprocess worker never picked the task")
        os.killpg(proc.pid, signal.SIGKILL)  # worker and its tool child die
    finally:
        proc.wait()
    await asyncio.sleep(3)  # > lease_seconds (2)
    stats = await tick(worker)
    assert stats["lease_expired"] == 1
    await tick(worker)  # retrying -> queued (attempt 2) + enqueue
    d = await drain_until_terminal(client, analyst, worker, t["id"])
    assert d["task"]["state"] == "succeeded" and d["task"]["attempt"] == 2
    assert "task.lease_expired" in [e["type"] for e in d["events"]]


async def test_submit_while_redis_down_is_not_lost(app, settings, worker, analyst):
    dead = TaskQueue(make_redis("redis://127.0.0.1:1/0"), settings.stream_name, settings.consumer_group)
    async with app.state.sessionmaker() as db:
        from sqlalchemy import select
        from app.storage.models import User
        uid = (await db.execute(select(User.id).where(User.email == analyst["email"]))).scalar_one()
        task = await orchestrator.submit_task(db, dead, user_id=uid, project_id=uuid.UUID(analyst["project_id"]),
                                              tool_id="uip.demo.echo", inputs={"message": "late"}, case_id=None,
                                              investigation_id=None, timeout_seconds=None, default_timeout=60)
    assert task.state == "queued"
    assert await run_once(worker, block_ms=200) == []  # nothing in the stream
    await asyncio.sleep(1.2)  # > pending_requeue_seconds
    assert (await tick(worker))["reenqueued"] >= 1
    for _ in range(30):
        await run_once(worker, block_ms=300)
        async with app.state.sessionmaker() as db:
            from app.storage.models import TaskRun
            state = (await db.get(TaskRun, task.id)).state
        if state == "succeeded":
            break
    assert state == "succeeded"


async def test_service_worker_reports(worker):
    assert await service_tick(worker) == {}
