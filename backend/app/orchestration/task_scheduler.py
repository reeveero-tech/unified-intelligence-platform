"""
Component: TaskScheduler  (orchestration/task_scheduler)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Time-based triggers (cron/one-off) that submit runs.

To be developed in this file:
  - Schedule storage
  - Cron evaluation in scheduler worker

Inputs:  Schedules
Outputs: RunRequest
Connects to: orchestrator, workers/scheduler_worker
Dependencies: redis (streams), sqlalchemy, app.contracts.tasks, app.contracts.events

Tests required (tests/unit/orchestration/test_task_scheduler.py):
  - test_task_scheduler: schedule storage
  - test_task_scheduler: cron evaluation in scheduler worker
"""
from __future__ import annotations


class TaskScheduler:
    """Implementation target for orchestration/task_scheduler. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("orchestration/task_scheduler is not implemented yet (phase 1 skeleton)")
