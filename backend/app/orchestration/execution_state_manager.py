"""
Component: ExecutionStateManager (orchestration/execution_state_manager)
Status: IMPLEMENTED (phase 1).
The ONLY place task_runs.state changes. Validates against contracts.tasks.ALLOWED_TRANSITIONS, bumps row_version,
stamps timestamps, writes a task_events row and, for terminal states, an audit_log entry - all in the caller's
transaction (caller holds the row lock via SELECT ... FOR UPDATE).
Tests: tests/integration/test_e2e.py, tests/integration/test_contracts.py
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts.tasks import TERMINAL_STATES, TaskState, can_transition
from app.core import audit_logging, event_management
from app.storage.models import TaskRun


class InvalidTransition(RuntimeError):
    pass


async def transition(session: AsyncSession, task: TaskRun, to: TaskState, *, actor: str | None,
                     payload: dict | None = None, **fields) -> None:
    src = TaskState(task.state)
    if not can_transition(src, to):
        raise InvalidTransition(f"{src.value} -> {to.value} not allowed for task {task.id}")
    now = datetime.now(timezone.utc)
    task.state = to.value
    task.row_version += 1
    if to == TaskState.QUEUED:
        task.queued_at = now
    elif to == TaskState.RUNNING:
        task.started_at = now
    if to in TERMINAL_STATES:
        task.finished_at = now
        task.lease_owner = None
        task.lease_expires_at = None
    for k, v in fields.items():
        setattr(task, k, v)
    await event_management.record_task_event(session, task, "task.state_changed", from_state=src.value,
                                             to_state=to.value, actor=actor, payload=payload)
    if to in TERMINAL_STATES:
        await audit_logging.append(session, f"task.{to.value}", actor=actor, target=f"task:{task.id}",
                                   payload={"tool_id": task.tool_id, "attempt": task.attempt,
                                            "error_code": task.error_code})
