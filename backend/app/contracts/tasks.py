"""
Contract: task envelopes and the task state machine (schema_version 2).
Status: IMPLEMENTED (phase 1).

TaskEnvelope travels API -> Redis Stream -> tool_worker. PostgreSQL (task_runs) is the source of truth;
the envelope only carries what the worker needs to start an attempt.
State machine change vs phase-0 (ADR-0014): FAILED/TIMED_OUT are terminal; a retry is RUNNING -> RETRYING -> QUEUED,
so a task never leaves a terminal state.
Connects: orchestration.orchestrator, orchestration.execution_state_manager, workers/tool_worker
Tests: tests/integration/test_contracts.py
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum


class TaskState(str, Enum):
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    RETRYING = "retrying"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"


TERMINAL_STATES = {TaskState.SUCCEEDED, TaskState.FAILED, TaskState.CANCELLED, TaskState.TIMED_OUT}

ALLOWED_TRANSITIONS: dict[TaskState, set[TaskState]] = {
    TaskState.PENDING: {TaskState.QUEUED, TaskState.CANCELLED},
    TaskState.QUEUED: {TaskState.RUNNING, TaskState.CANCELLED},
    TaskState.RUNNING: {TaskState.SUCCEEDED, TaskState.FAILED, TaskState.CANCELLED, TaskState.TIMED_OUT, TaskState.RETRYING},
    TaskState.RETRYING: {TaskState.QUEUED, TaskState.CANCELLED},
    TaskState.SUCCEEDED: set(),
    TaskState.FAILED: set(),
    TaskState.CANCELLED: set(),
    TaskState.TIMED_OUT: set(),
}


def can_transition(src: TaskState | str, dst: TaskState | str) -> bool:
    return TaskState(dst) in ALLOWED_TRANSITIONS[TaskState(src)]


@dataclass
class ErrorInfo:
    code: str            # e.g. tool_exit_nonzero, timeout, cancelled, worker_lost, isolation_unavailable
    message: str
    retryable: bool = False


@dataclass
class TaskEnvelope:
    task_id: str
    tool_id: str
    tool_version: str
    inputs: dict
    attempt: int
    timeout_seconds: int
    project_id: str
    created_by: str
    case_id: str | None = None
    investigation_id: str | None = None
    run_id: str | None = None
    step_id: str | None = None
    secret_refs: list[str] = field(default_factory=list)
    schema_version: int = 2

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "TaskEnvelope":
        if d.get("schema_version") != 2:
            raise ValueError(f"unsupported TaskEnvelope schema_version: {d.get('schema_version')}")
        return cls(**d)
