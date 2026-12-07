"""
Component: ToolLogging  (monitoring/tool_logging)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Captures and stores tool stdout/stderr per task run.

To be developed in this file:
  - Log streaming
  - Retention

Inputs:  Process output
Outputs: Log records
Connects to: runtime
Dependencies: structlog, psutil, app.core.events

Tests required (tests/unit/monitoring/test_tool_logging.py):
  - test_tool_logging: log streaming
  - test_tool_logging: retention
"""
from __future__ import annotations


class ToolLogging:
    """Implementation target for monitoring/tool_logging. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("monitoring/tool_logging is not implemented yet (phase 1 skeleton)")
