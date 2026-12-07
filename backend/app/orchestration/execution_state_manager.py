"""
Component: ExecutionStateManager  (orchestration/execution_state_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Authoritative task/run state machine persisted in PostgreSQL.

To be developed in this file:
  - State transitions (pending→queued→running→succeeded/failed/cancelled/timed_out)
  - Optimistic locking

Inputs:  State events
Outputs: task_runs rows
Connects to: orchestrator, monitoring.task_monitoring
Dependencies: redis (streams), sqlalchemy, app.contracts.tasks, app.contracts.events

Tests required (tests/unit/orchestration/test_execution_state_manager.py):
  - test_execution_state_manager: state transitions (pending→queued→running→succeeded/failed/cancelled/timed_out)
  - test_execution_state_manager: optimistic locking
"""
from __future__ import annotations


class ExecutionStateManager:
    """Implementation target for orchestration/execution_state_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("orchestration/execution_state_manager is not implemented yet (phase 1 skeleton)")
