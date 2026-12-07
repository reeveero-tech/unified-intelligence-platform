"""
Component: WorkflowEngine (orchestration/workflow_engine)
Status: IMPLEMENTED (phase 2 core). Executes a workflow definition (manifests/schema/workflow.schema.json) as a DAG:
  - steps run when all `needs` are terminal; independent steps run in parallel up to `max_parallel`
  - fan-out: `foreach` expands a step over a list from inputs/earlier outputs; fan-in: a step needing it gets the list
  - `when`: transition condition evaluated against prior outputs (safe expression subset, no eval)
  - `approval: true`: step enters awaiting_approval and the run pauses until approve()/reject()
  - failure policy per step: `on_failure: fail_run | continue | skip_dependents`; skipped steps are `skipped`
  - every state change is written through the CheckpointStore BEFORE acting, so resume() after a crash continues
    from the last checkpoint: succeeded steps are never re-run; steps that were `running` are re-dispatched
  - an event is appended for every step transition
The step executor is injected (production: submits a UIP task via orchestrator and awaits its terminal state).
Tests: tests/unit/test_workflow_engine.py
"""
from __future__ import annotations

import asyncio
import copy
import json
import operator
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable, Protocol

STEP_STATES = ("pending", "running", "awaiting_approval", "succeeded", "failed", "skipped", "cancelled")
RUN_STATES = ("running", "paused", "awaiting_approval", "succeeded", "failed", "cancelled")
TERMINAL = {"succeeded", "failed", "skipped", "cancelled"}
_OPS = {"==": operator.eq, "!=": operator.ne, ">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le,
        "in": lambda a, b: a in b}
_COND = re.compile(r"^\s*([\w.\[\]]+)\s*(==|!=|>=|<=|>|<|in)\s*(.+?)\s*$")


class WorkflowError(ValueError):
    pass


def resolve(path: str, ctx: dict) -> Any:
    cur: Any = ctx
    for part in path.split("."):
        cur = cur.get(part) if isinstance(cur, dict) else None
    return cur


def evaluate(cond: str | None, ctx: dict) -> bool:
    if not cond:
        return True
    m = _COND.match(cond)
    if not m:
        raise WorkflowError(f"unsupported condition: {cond!r}")
    left, op, right = m.groups()
    return bool(_OPS[op](resolve(left, ctx), json.loads(right)))


def validate(defn: dict) -> None:
    ids = [s["id"] for s in defn.get("steps", [])]
    if len(ids) != len(set(ids)):
        raise WorkflowError("duplicate step ids")
    for s in defn["steps"]:
        for n in s.get("needs", []):
            if n not in ids:
                raise WorkflowError(f"{s['id']} needs unknown step {n}")
    seen, stack = set(), set()
    deps = {s["id"]: s.get("needs", []) for s in defn["steps"]}

    def visit(n: str) -> None:
        if n in stack:
            raise WorkflowError(f"cycle at {n}")
        if n in seen:
            return
        stack.add(n)
        for d in deps[n]:
            visit(d)
        stack.discard(n)
        seen.add(n)

    for n in deps:
        visit(n)


class CheckpointStore(Protocol):
    async def save(self, run: dict) -> None: ...
    async def load(self, run_id: str) -> dict | None: ...


@dataclass
class FileCheckpointStore:
    directory: Path

    async def save(self, run: dict) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        tmp = self.directory / f"{run['run_id']}.tmp"
        tmp.write_text(json.dumps(run))
        tmp.replace(self.directory / f"{run['run_id']}.json")

    async def load(self, run_id: str) -> dict | None:
        p = self.directory / f"{run_id}.json"
        return json.loads(p.read_text()) if p.exists() else None


Executor = Callable[[dict, dict], Awaitable[dict]]  # (step, inputs) -> outputs ; raise to fail


@dataclass
class WorkflowEngine:
    store: CheckpointStore
    executor: Executor
    max_parallel: int = 4
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def start(self, run_id: str, defn: dict, inputs: dict) -> dict:
        validate(defn)
        run = {"run_id": run_id, "definition": defn, "inputs": inputs, "state": "running", "events": [],
               "steps": {s["id"]: {"state": "pending", "attempt": 0, "output": None, "error": None}
                         for s in defn["steps"]}}
        await self._event(run, None, "run.started")
        return await self._drive(run)

    async def resume(self, run_id: str) -> dict:
        run = await self.store.load(run_id)
        if run is None:
            raise WorkflowError(f"unknown run {run_id}")
        for sid, st in run["steps"].items():
            if st["state"] == "running":  # interrupted mid-step: re-dispatch (executor must be idempotent per attempt)
                st["state"] = "pending"
                await self._event(run, sid, "step.requeued_after_interrupt")
        if run["state"] == "paused":
            run["state"] = "running"
        return await self._drive(run)

    async def pause(self, run_id: str) -> dict:
        run = await self.store.load(run_id)
        run["state"] = "paused"
        await self._event(run, None, "run.paused")
        return run

    async def decide(self, run_id: str, step_id: str, approved: bool, actor: str, reason: str = "") -> dict:
        run = await self.store.load(run_id)
        st = run["steps"][step_id]
        if st["state"] != "awaiting_approval":
            raise WorkflowError(f"{step_id} is not awaiting approval")
        st["approval"] = {"approved": approved, "actor": actor, "reason": reason, "at": time.time()}
        if approved:
            st["state"] = "pending"
            st["approved"] = True
            await self._event(run, step_id, "step.approved", actor=actor)
        else:
            st["state"] = "skipped"
            st["error"] = f"rejected by {actor}: {reason}"
            await self._event(run, step_id, "step.rejected", actor=actor)
        run["state"] = "running"
        return await self._drive(run)

    async def _event(self, run: dict, step: str | None, kind: str, **extra: Any) -> None:
        run["events"].append({"at": time.time(), "step": step, "event": kind, **extra})
        await self.store.save(run)

    def _ctx(self, run: dict) -> dict:
        return {"inputs": run["inputs"], "steps": {k: {"output": v["output"], "state": v["state"]}
                                                    for k, v in run["steps"].items()}}

    async def _drive(self, run: dict) -> dict:
        steps = {s["id"]: s for s in run["definition"]["steps"]}
        limit = run["definition"].get("max_parallel", self.max_parallel)
        inflight: dict[asyncio.Task, str] = {}
        while True:
            if run["state"] == "paused":
                break
            for sid, s in steps.items():
                st = run["steps"][sid]
                if st["state"] != "pending" or len(inflight) >= limit:
                    continue
                deps = [run["steps"][d] for d in s.get("needs", [])]
                if any(d["state"] not in TERMINAL for d in deps):
                    continue
                if any(d["state"] in ("failed", "skipped") and steps[n].get("on_failure", "fail_run") != "continue"
                       for n, d in zip(s.get("needs", []), deps)):
                    st["state"] = "skipped"
                    await self._event(run, sid, "step.skipped", reason="upstream failed/skipped")
                    continue
                ctx = self._ctx(run)
                if not evaluate(s.get("when"), ctx):
                    st["state"] = "skipped"
                    await self._event(run, sid, "step.skipped", reason=f"condition false: {s.get('when')}")
                    continue
                if s.get("approval") and not st.get("approved"):
                    st["state"] = "awaiting_approval"
                    await self._event(run, sid, "step.awaiting_approval")
                    continue
                st["state"] = "running"
                st["attempt"] += 1
                await self._event(run, sid, "step.started", attempt=st["attempt"])
                inflight[asyncio.ensure_future(self._run_step(s, ctx))] = sid
            if not inflight:
                break
            done, _ = await asyncio.wait(inflight, return_when=asyncio.FIRST_COMPLETED)
            for t in done:
                sid = inflight.pop(t)
                st = run["steps"][sid]
                try:
                    st["output"] = t.result()
                    st["state"] = "succeeded"
                    await self._event(run, sid, "step.succeeded")
                except Exception as e:  # noqa: BLE001
                    retries = steps[sid].get("retries", 0)
                    if st["attempt"] <= retries:
                        st["state"] = "pending"
                        await self._event(run, sid, "step.retrying", error=str(e)[:500])
                    else:
                        st["state"] = "failed"
                        st["error"] = str(e)[:2000]
                        await self._event(run, sid, "step.failed", error=st["error"])
                        if steps[sid].get("on_failure", "fail_run") == "fail_run":
                            for osid, ost in run["steps"].items():
                                if ost["state"] in ("pending", "awaiting_approval"):
                                    ost["state"] = "cancelled"
            run["steps"] = run["steps"]
        states = {v["state"] for v in run["steps"].values()}
        if run["state"] == "paused":
            pass
        elif "awaiting_approval" in states:
            run["state"] = "awaiting_approval"
        elif "failed" in states and any(steps[k].get("on_failure", "fail_run") == "fail_run"
                                        for k, v in run["steps"].items() if v["state"] == "failed"):
            run["state"] = "failed"
        else:
            run["state"] = "succeeded"
        await self._event(run, None, f"run.{run['state']}")
        return run

    async def _run_step(self, step: dict, ctx: dict) -> Any:
        args = {k: resolve(v[2:-1], ctx) if isinstance(v, str) and v.startswith("${") else v
                for k, v in step.get("with", {}).items()}
        if "foreach" in step:  # fan-out: one executor call per item, gathered (fan-in) as a list
            items = resolve(step["foreach"], ctx) or []
            sem = asyncio.Semaphore(step.get("max_parallel", self.max_parallel))

            async def one(item: Any) -> Any:
                async with sem:
                    return await self.executor(step, {**copy.deepcopy(args), "item": item})
            return await asyncio.gather(*(one(i) for i in items))
        return await self.executor(step, args)
