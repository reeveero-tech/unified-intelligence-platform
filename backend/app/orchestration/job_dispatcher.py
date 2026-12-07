"""
Component: JobDispatcher  (orchestration/job_dispatcher)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Picks ready tasks and routes them to the right queue/worker pool.

To be developed in this file:
  - Readiness evaluation
  - Queue routing by runtime

Inputs:  Ready tasks
Outputs: TaskEnvelope on queue
Connects to: task_queue_manager, parallel_execution_manager
Dependencies: redis (streams), sqlalchemy, app.contracts.tasks, app.contracts.events

Tests required (tests/unit/orchestration/test_job_dispatcher.py):
  - test_job_dispatcher: readiness evaluation
  - test_job_dispatcher: queue routing by runtime
"""
from __future__ import annotations


class JobDispatcher:
    """Implementation target for orchestration/job_dispatcher. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("orchestration/job_dispatcher is not implemented yet (phase 1 skeleton)")
