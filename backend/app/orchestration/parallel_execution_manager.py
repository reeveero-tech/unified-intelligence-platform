"""
Component: ParallelExecutionManager  (orchestration/parallel_execution_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Concurrency limits globally, per tool and per run.

To be developed in this file:
  - Semaphores in Redis
  - Per-tool limits from manifest

Inputs:  Dispatch requests
Outputs: Permits
Connects to: job_dispatcher
Dependencies: redis (streams), sqlalchemy, app.contracts.tasks, app.contracts.events

Tests required (tests/unit/orchestration/test_parallel_execution_manager.py):
  - test_parallel_execution_manager: semaphores in redis
  - test_parallel_execution_manager: per-tool limits from manifest
"""
from __future__ import annotations


class ParallelExecutionManager:
    """Implementation target for orchestration/parallel_execution_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("orchestration/parallel_execution_manager is not implemented yet (phase 1 skeleton)")
