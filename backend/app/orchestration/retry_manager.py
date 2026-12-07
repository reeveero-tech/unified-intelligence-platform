"""
Component: RetryManager  (orchestration/retry_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Retry policies (max attempts, backoff, retryable error classes).

To be developed in this file:
  - Policy model
  - Backoff calculation

Inputs:  Failed TaskResult
Outputs: Retry decision
Connects to: execution_state_manager
Dependencies: redis (streams), sqlalchemy, app.contracts.tasks, app.contracts.events

Tests required (tests/unit/orchestration/test_retry_manager.py):
  - test_retry_manager: policy model
  - test_retry_manager: backoff calculation
"""
from __future__ import annotations


class RetryManager:
    """Implementation target for orchestration/retry_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("orchestration/retry_manager is not implemented yet (phase 1 skeleton)")
