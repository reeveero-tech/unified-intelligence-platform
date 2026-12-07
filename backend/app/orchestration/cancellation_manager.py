"""
Component: CancellationManager  (orchestration/cancellation_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  User/system cancellation of runs and tasks, propagated to workers.

To be developed in this file:
  - Cancel API
  - Cancel signal channel
  - Cleanup hooks

Inputs:  Cancel requests
Outputs: Cancel signals
Connects to: tool_runtime, execution_state_manager
Dependencies: redis (streams), sqlalchemy, app.contracts.tasks, app.contracts.events

Tests required (tests/unit/orchestration/test_cancellation_manager.py):
  - test_cancellation_manager: cancel api
  - test_cancellation_manager: cancel signal channel
  - test_cancellation_manager: cleanup hooks
"""
from __future__ import annotations


class CancellationManager:
    """Implementation target for orchestration/cancellation_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("orchestration/cancellation_manager is not implemented yet (phase 1 skeleton)")
