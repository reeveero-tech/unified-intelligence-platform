"""
Component: TaskMonitoring  (monitoring/task_monitoring)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Live task state feed for UI (SSE/WebSocket).

To be developed in this file:
  - Event stream endpoint

Inputs:  State events
Outputs: Stream
Connects to: frontend TaskMonitor
Dependencies: structlog, psutil, app.core.events

Tests required (tests/unit/monitoring/test_task_monitoring.py):
  - test_task_monitoring: event stream endpoint
"""
from __future__ import annotations


class TaskMonitoring:
    """Implementation target for monitoring/task_monitoring. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("monitoring/task_monitoring is not implemented yet (phase 1 skeleton)")
