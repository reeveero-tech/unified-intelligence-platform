"""
Component: TimeoutManager  (orchestration/timeout_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Enforces per-task deadlines; signals workers to kill.

To be developed in this file:
  - Deadline tracking
  - Timeout sweeper

Inputs:  Running tasks
Outputs: Cancellation signals
Connects to: cancellation_manager
Dependencies: redis (streams), sqlalchemy, app.contracts.tasks, app.contracts.events

Tests required (tests/unit/orchestration/test_timeout_manager.py):
  - test_timeout_manager: deadline tracking
  - test_timeout_manager: timeout sweeper
"""
from __future__ import annotations


class TimeoutManager:
    """Implementation target for orchestration/timeout_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("orchestration/timeout_manager is not implemented yet (phase 1 skeleton)")
