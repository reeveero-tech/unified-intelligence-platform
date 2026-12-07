"""
Worker process: service_worker
Status: IMPLEMENTED (phase 1) as a supervisor for manifests with run.long_running=true: it discovers them in the
registry, and reports each as `unsupported` in Redis (uip:services:<tool_id>) because long-running services need the
isolated container runner (phase 3, ADR-0015) - it never starts them with weaker isolation. With no such tools
registered (current state) it only heartbeats.
Tests: tests/integration/test_recovery.py::test_service_worker_reports
"""
from __future__ import annotations

import asyncio
import json
import logging

from app.tools.tool_registry import list_tools
from workers.common import WorkerContext, heartbeat, install_stop_signals, make_context

log = logging.getLogger("uip.service_worker")


async def tick(ctx: WorkerContext) -> dict:
    async with ctx.sm() as db:
        tools = [t for t in await list_tools(db) if t.manifest["run"].get("long_running")]
    report = {}
    for t in tools:
        report[t.id] = "unsupported: requires container runner (phase 3)"
        await ctx.redis.set(f"uip:services:{t.id}", json.dumps({"status": report[t.id]}), ex=60)
    return report


async def main() -> None:
    ctx = make_context("service-worker")
    stop = asyncio.Event()
    install_stop_signals(stop)
    while not stop.is_set():
        try:
            await heartbeat(ctx)
            await tick(ctx)
        except Exception as e:  # noqa: BLE001
            log.warning("service tick failed (%s)", type(e).__name__)
        try:
            await asyncio.wait_for(stop.wait(), 10)
        except asyncio.TimeoutError:
            pass
    await ctx.close()


if __name__ == "__main__":
    asyncio.run(main())
