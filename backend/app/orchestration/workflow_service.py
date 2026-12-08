"""
Component: WorkflowService (orchestration/workflow_service)
Status: IMPLEMENTED (phase 4): durable multi-tool workflow runs.

Responsibilities
  - persist a workflow definition (`workflows`) and a run (`runs.checkpoint`) in PostgreSQL
  - drive the pure DAG engine (orchestration.workflow_engine) with a checkpoint store backed by the database
  - provide the production step executor: submits one UIP task per step through the orchestrator, binds its outputs by
    contract (ResultEnvelope artifacts), and passes them to dependants
  - resume interrupted runs after a service restart: succeeded steps are never re-run, `running` steps are
    re-dispatched, and a step whose task already succeeded is bound to the stored result instead of running again
Tests: tests/integration/test_workflow_api.py (real tasks, no mocks), tests/unit/test_workflow_service.py
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.contracts.tasks import TERMINAL_STATES
from app.orchestration import orchestrator
from app.orchestration.workflow_engine import WorkflowEngine, WorkflowError, validate
from app.storage.models import Run, TaskRun, Workflow

log = logging.getLogger("uip.workflow")

STALE_AFTER_SECONDS = 30


class StepFailed(RuntimeError):
    pass


class DbCheckpointStore:
    """Engine checkpoint -> runs.checkpoint, so a run survives the API process."""

    def __init__(self, sm: async_sessionmaker, run_id: uuid.UUID) -> None:
        self.sm, self.run_id = sm, run_id

    async def save(self, run: dict) -> None:
        async with self.sm() as s:
            row = await s.get(Run, self.run_id)
            if row is None:
                return
            row.checkpoint = run
            row.state = run.get("state", row.state)
            row.updated_at = datetime.now(timezone.utc)
            await s.commit()

    async def load(self, run_id: str) -> dict | None:
        async with self.sm() as s:
            row = await s.get(Run, self.run_id)
            return row.checkpoint if row and row.checkpoint else None


def make_executor(sm: async_sessionmaker, queue, settings, run_id: uuid.UUID, project_id: uuid.UUID,
                  user_id: uuid.UUID, timeout_seconds: int | None = None):
    """Step executor bound to one run: one task per step, outputs passed by contract."""

    async def executor(step: dict, inputs: dict) -> dict:
        step_id = step["id"]
        async with sm() as s:
            done = (await s.execute(select(TaskRun).where(TaskRun.run_id == run_id, TaskRun.step_id == step_id,
                                                          TaskRun.state == "succeeded")
                                    .order_by(TaskRun.created_at.desc()))).scalar_one_or_none()
            if done is not None:   # resume/idempotency: the step already produced a stored result
                return _outputs(done)
            task = await orchestrator.submit_task(s, queue, user_id=user_id, project_id=project_id,
                                                  tool_id=step["tool"], inputs=inputs, case_id=None,
                                                  investigation_id=None, timeout_seconds=timeout_seconds,
                                                  default_timeout=settings.default_timeout_seconds,
                                                  settings=settings, run_id=run_id, step_id=step_id)
            task_id = task.id
        deadline = asyncio.get_event_loop().time() + (timeout_seconds or settings.default_timeout_seconds) + 60
        while True:
            async with sm() as s:
                t = await s.get(TaskRun, task_id)
                if t is None:
                    raise StepFailed(f"{step_id}: task disappeared")
                if t.state in TERMINAL_STATES:
                    if t.state != "succeeded":
                        raise StepFailed(f"{step_id}: task {t.state}: {t.error_code} {t.error_message or ''}".strip())
                    return _outputs(t)
            if asyncio.get_event_loop().time() > deadline:
                raise StepFailed(f"{step_id}: task did not finish within the run budget")
            await asyncio.sleep(0.2)

    return executor


def _outputs(task: TaskRun) -> dict:
    res = task.result or {}
    arts = res.get("artifacts") or []
    by_type: dict[str, object] = {}
    for a in arts:
        key = (a.get("type") or "artifact").replace("entity.", "")
        by_type.setdefault(key, a.get("value"))
        if a.get("type") == "text":
            by_type["text"] = a.get("value")
    return {"status": res.get("status"), "artifacts": arts, **by_type}


async def create_workflow(session: AsyncSession, name: str, definition: dict) -> Workflow:
    validate(definition)
    existing = (await session.execute(select(Workflow).where(Workflow.name == name)
                                      .order_by(Workflow.version.desc()))).scalars().first()
    wf = Workflow(name=name, version=(existing.version + 1) if existing else 1, definition=definition)
    session.add(wf)
    await session.flush()
    return wf


async def create_run(session: AsyncSession, workflow: Workflow, project_id: uuid.UUID, user_id: uuid.UUID,
                     inputs: dict) -> Run:
    run = Run(workflow_id=workflow.id, project_id=project_id, state="pending",
              checkpoint={"run_id": "", "inputs": inputs, "steps": {}, "events": []}, created_by=user_id)
    session.add(run)
    await session.flush()
    return run


async def drive(app_state, run_id: uuid.UUID, *, resume: bool = False) -> dict:
    """Run (or resume) one workflow run. Safe to call from the API process or from a recovery pass."""
    sm = app_state.sessionmaker
    async with sm() as s:
        run = await s.get(Run, run_id)
        if run is None:
            raise WorkflowError(f"unknown run {run_id}")
        wf = await s.get(Workflow, run.workflow_id) if run.workflow_id else None
        if wf is None:
            raise WorkflowError("run has no workflow definition")
        definition, inputs, project_id, user_id = wf.definition, (run.checkpoint or {}).get("inputs", {}), run.project_id, run.created_by
        run.state = "running"
        await s.commit()
    store = DbCheckpointStore(sm, run_id)
    engine = WorkflowEngine(store=store, max_parallel=definition.get("max_parallel", 4),
                            executor=make_executor(sm, app_state.queue, app_state.settings, run_id, project_id, user_id))
    rid = str(run_id)
    if resume:
        try:
            return await engine.resume(rid)
        except WorkflowError:
            pass  # no checkpoint yet: treat as a fresh start
    return await engine.start(rid, definition, inputs)


async def resume_interrupted(app_state) -> list[str]:
    """After a restart: continue every run that was `running` when the process died."""
    resumed = []
    async with app_state.sessionmaker() as s:
        rows = (await s.execute(select(Run).where(Run.state.in_(["running", "pending"])))).scalars().all()
    for run in rows:
        try:
            asyncio.create_task(drive(app_state, run.id, resume=True))
            resumed.append(str(run.id))
        except Exception as e:  # noqa: BLE001
            log.warning("resume of %s failed: %s", run.id, e)
    return resumed


async def cancel_run(app_state, run_id: uuid.UUID) -> dict:
    async with app_state.sessionmaker() as s:
        run = await s.get(Run, run_id)
        if run is None:
            raise WorkflowError(f"unknown run {run_id}")
        tasks = (await s.execute(select(TaskRun).where(TaskRun.run_id == run_id,
                                                        TaskRun.state.in_(["pending", "queued", "running", "retrying"])))).scalars().all()
        for t in tasks:
            try:
                await orchestrator.cancel_task(s, t, actor="run-cancel")
            except orchestrator.SubmitError:
                pass
        run.state = "cancelled"
        cp = run.checkpoint or {}
        cp["state"] = "cancelled"
        run.checkpoint = cp
        await s.commit()
    return {"run_id": str(run_id), "state": "cancelled", "cancelled_tasks": len(tasks)}
