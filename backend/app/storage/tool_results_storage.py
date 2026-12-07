"""
Component: ToolResultsStorage  (storage/tool_results_storage)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Stores raw tool outputs (stdout, files) linked to task_runs.

To be developed in this file:
  - Result write/read
  - Retention

Inputs:  ProcessOutcome
Outputs: ResultRef
Connects to: orchestration.result_routing
Dependencies: sqlalchemy, asyncpg, redis, local filesystem (pathlib)

Tests required (tests/unit/storage/test_tool_results_storage.py):
  - test_tool_results_storage: result write/read
  - test_tool_results_storage: retention
"""
from __future__ import annotations


class ToolResultsStorage:
    """Implementation target for storage/tool_results_storage. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("storage/tool_results_storage is not implemented yet (phase 1 skeleton)")
