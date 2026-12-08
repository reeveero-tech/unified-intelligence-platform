"""
Component: Orchestrator (orchestration/orchestrator)
Status: IMPLEMENTED (phase 1) for single-tool tasks: submit (validate inputs against the registered manifest,
check case/investigation belong to the project, persist task + events + audit, then enqueue after commit) and
cancel. If Redis is down at submit time the task stays `queued` in PostgreSQL and the scheduler re-enqueues it.
Multi-step workflow expansion (DAG) is phase 2 - `runs.checkpoint` and `task_runs.run_id/step_id` are in place.
Tests: tests/integration/test_api.py, tests/integration/test_e2e.py
"""
from __future__ import annotations

import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts.tasks import TERMINAL_STATES, TaskState
from app.core import audit_logging, event_management
from app.integrations.input_mapping import validate_inputs
from app.orchestration.execution_state_manager import transition
from app.orchestration import resource_manager
from app.orchestration.task_queue_manager import TaskQueue
from app.storage.models import Case, Investigation, TaskRun
from app.tools.tool_registry import get_tool

log = logging.getLogger("uip.orchestrator")


class SubmitError(ValueError):
    pass


async def submit_task(db: AsyncSession, queue: TaskQueue, *, user_id: uuid.UUID, project_id: uuid.UUID, tool_id: str,
                      inputs: dict, case_id: uuid.UUID | None, investigation_id: uuid.UUID | None,
                      timeout_seconds: int | None, default_timeout: int, settings=None, run_id=None,
                      step_id=None) -> TaskRun:
    if settings is not None:
        try:
            await resource_manager.admit(db, settings, project_id)
        except resource_manager.AdmissionRefused as e:
            raise SubmitError(f"{e.code}: {e}") from None
    manifest = await get_tool(db, tool_id)
    if manifest.data["status"]["integration"] != "integrated":
        raise SubmitError(f"tool {tool_id} is not integrated")
    clean = validate_inputs(manifest.inputs, inputs)
    if case_id:
        case = await db.get(Case, case_id)
        if not case or case.project_id != project_id:
            raise SubmitError("case does not belong to project")
    if investigation_id:
        inv = await db.get(Investigation, investigation_id)
        case = inv and await db.get(Case, inv.case_id)
        if not case or case.project_id != project_id:
            raise SubmitError("investigation does not belong to project")
    limit = manifest.resources.get("timeout_seconds", default_timeout)
    task = TaskRun(project_id=project_id, run_id=run_id, step_id=step_id, case_id=case_id,
                   investigation_id=investigation_id, tool_id=tool_id,
                   tool_version=manifest.version, manifest_sha256=manifest.sha256, inputs=clean, state="pending",
                   attempt=1, max_attempts=manifest.retry.get("max_attempts", 1),
                   timeout_seconds=min(timeout_seconds or limit, limit), created_by=user_id, row_version=0,
                   cancel_requested=False)
    db.add(task)
    await db.flush()
    await event_management.record_task_event(db, task, "task.created", to_state="pending", actor=str(user_id),
                                             payload={"tool_id": tool_id, "tool_version": manifest.version})
    await audit_logging.append(db, "task.created", actor=str(user_id), target=f"task:{task.id}",
                               payload={"tool_id": tool_id, "project_id": str(project_id)})
    await transition(db, task, TaskState.QUEUED, actor="orchestrator")
    await db.commit()
    try:
        await queue.enqueue(str(task.id), task.attempt)
    except Exception as e:  # noqa: BLE001 - durable in DB; scheduler re-enqueues
        log.warning("enqueue failed for %s (%s); scheduler will retry", task.id, type(e).__name__)
    return task


async def cancel_task(db: AsyncSession, task: TaskRun, actor: str) -> str:
    if TaskState(task.state) in TERMINAL_STATES:
        raise SubmitError(f"task already {task.state}")
    if task.state == TaskState.RUNNING.value:
        task.cancel_requested = True
        await event_management.record_task_event(db, task, "task.cancel_requested", actor=actor)
        await audit_logging.append(db, "task.cancel_requested", actor=actor, target=f"task:{task.id}")
        result = "cancel_requested"
    else:
        await transition(db, task, TaskState.CANCELLED, actor=actor, error_code="cancelled", error_message="cancelled before start")
        result = "cancelled"
    await db.commit()
    return result
