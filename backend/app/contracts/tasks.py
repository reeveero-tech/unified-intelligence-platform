"""
Contract: task/run envelopes exchanged between orchestrator, queues and workers.
Develop: serialization to/from Redis Streams; schema versioning.
Connects: orchestration.*, workers/tool_worker, tools.tool_execution_manager
Tests: round-trip serialization; state transition validity.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum

class TaskState(str, Enum):
    PENDING = "pending"; QUEUED = "queued"; RUNNING = "running"; SUCCEEDED = "succeeded"
    FAILED = "failed"; CANCELLED = "cancelled"; TIMED_OUT = "timed_out"; RETRYING = "retrying"

ALLOWED_TRANSITIONS = {
    TaskState.PENDING: {TaskState.QUEUED, TaskState.CANCELLED},
    TaskState.QUEUED: {TaskState.RUNNING, TaskState.CANCELLED},
    TaskState.RUNNING: {TaskState.SUCCEEDED, TaskState.FAILED, TaskState.CANCELLED, TaskState.TIMED_OUT},
    TaskState.FAILED: {TaskState.RETRYING}, TaskState.TIMED_OUT: {TaskState.RETRYING},
    TaskState.RETRYING: {TaskState.QUEUED},
    TaskState.SUCCEEDED: set(), TaskState.CANCELLED: set(),
}

@dataclass
class TaskEnvelope:
    schema_version: int
    task_id: str
    run_id: str
    investigation_id: str | None
    tool_id: str
    tool_version: str
    inputs: dict
    secret_refs: list[str] = field(default_factory=list)
    timeout_seconds: int = 600
    attempt: int = 1
