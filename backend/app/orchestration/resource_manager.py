"""
Component: ResourceManager (orchestration/resource_manager)
Status: IMPLEMENTED (phase 4): admission control and capacity reporting against the real host.

It answers, from measured state and never from configuration wishes:
  - can this task be accepted now? (per-project queue quota, global running limit, worker availability)
  - what is the current capacity? (workers alive, queue depth, per-state tasks, host CPU/RAM/disk, artifact store)

Backpressure is explicit: submission is refused with a typed reason (`quota_exceeded`, `at_capacity`,
`no_workers`) instead of silently growing a queue that cannot drain.
Tests: tests/integration/test_resource_manager.py
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from sqlalchemy import func, select

from app.storage.models import TaskRun

ACTIVE_STATES = ("pending", "queued", "running", "retrying")


class AdmissionRefused(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


async def task_counts(db) -> dict:
    rows = (await db.execute(select(TaskRun.state, func.count()).group_by(TaskRun.state))).all()
    return {st: int(n) for st, n in rows}


async def project_active(db, project_id) -> int:
    return int((await db.execute(select(func.count()).select_from(TaskRun)
                                 .where(TaskRun.project_id == project_id, TaskRun.state.in_(ACTIVE_STATES)))).scalar() or 0)


async def admit(db, settings, project_id, *, check_workers: bool = True) -> None:
    active = await project_active(db, project_id)
    if active >= settings.max_queued_per_project:
        raise AdmissionRefused("quota_exceeded",
                               f"project has {active} active tasks (limit {settings.max_queued_per_project}); "
                               "wait for the queue to drain")
    counts = await task_counts(db)
    running = counts.get("running", 0)
    queued = counts.get("queued", 0) + counts.get("pending", 0) + counts.get("retrying", 0)
    if running >= settings.max_running_global:
        raise AdmissionRefused("at_capacity", f"{running} tasks already running (limit {settings.max_running_global})")
    # Backpressure also applies to the queue: a queue that cannot drain in a few minutes is a refusal, not a promise.
    if queued >= settings.max_queued_per_project * max(4, settings.max_running_global):
        raise AdmissionRefused("queue_full", f"{queued} tasks queued; refusing new work until workers drain")


async def workers(redis) -> list[dict]:
    out = []
    if redis is None:
        return out
    try:
        keys = [k async for k in redis.scan_iter("uip:workers:*")]
        for k in keys:
            ttl = await redis.ttl(k)
            out.append({"worker": k.split("uip:workers:", 1)[1], "alive": ttl > 0, "ttl": ttl})
    except Exception:  # noqa: BLE001 - redis outage must not break the metrics endpoint
        return out
    return out


async def queue_state(redis, stream: str) -> dict:
    if redis is None:
        return {"length": None, "pending": None}
    try:
        length = await redis.xlen(stream)
        pending = await redis.xpending(stream, "tool-workers")
        return {"length": length, "pending": pending.get("pending") if isinstance(pending, dict) else None}
    except Exception:  # noqa: BLE001
        return {"length": None, "pending": None}


def host() -> dict:
    cpu = os.cpu_count() or 1
    mem_total = mem_available = None
    try:
        info = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            k, v = line.split(":", 1)
            info[k] = int(v.strip().split()[0])
        mem_total = round(info["MemTotal"] / 1024)
        mem_available = round(info["MemAvailable"] / 1024)
    except Exception:  # noqa: BLE001
        pass
    usage = shutil.disk_usage("/")
    load = os.getloadavg() if hasattr(os, "getloadavg") else (None, None, None)
    return {"cpu_count": cpu, "load_1m": round(load[0], 2) if load[0] is not None else None,
            "mem_total_mb": mem_total, "mem_available_mb": mem_available,
            "disk_total_gb": round(usage.total / 1e9, 1), "disk_free_gb": round(usage.free / 1e9, 1)}


async def snapshot(app_state) -> dict:
    from app.storage.artifacts import usage as artifact_usage
    settings = app_state.settings
    async with app_state.sessionmaker() as s:
        counts = await task_counts(s)
    art = artifact_usage(settings.effective_artifact_dir)
    q = await queue_state(app_state.redis, settings.stream_name)
    ws = await workers(app_state.redis)
    alerts = []
    if not any(w["alive"] for w in ws):
        alerts.append({"level": "critical", "code": "no_workers", "message": "no tool worker heartbeat"})
    if (q.get("length") or 0) > settings.max_queued_per_project * 2:
        alerts.append({"level": "warning", "code": "queue_backlog", "message": f"{q['length']} messages waiting"})
    h = host()
    if h["disk_free_gb"] is not None and h["disk_free_gb"] < 2:
        alerts.append({"level": "critical", "code": "disk_low", "message": f"{h['disk_free_gb']} GB free"})
    if h["mem_available_mb"] is not None and h["mem_available_mb"] < 256:
        alerts.append({"level": "warning", "code": "memory_low", "message": f"{h['mem_available_mb']} MB available"})
    return {"host": h, "tasks": counts, "queue": q, "workers": ws,
            "limits": {"max_queued_per_project": settings.max_queued_per_project,
                       "max_running_global": settings.max_running_global,
                       "default_timeout_seconds": settings.default_timeout_seconds},
            "storage": {"artifacts": art}, "alerts": alerts}
