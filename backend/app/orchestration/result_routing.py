"""
Component: ResultRouting  (orchestration/result_routing)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Routes ToolResult outputs to storage, data pipeline and downstream step inputs.

To be developed in this file:
  - Output → step binding
  - Result persistence trigger
  - Data pipeline handoff

Inputs:  ToolResult
Outputs: Stored results, bound inputs
Connects to: storage.tool_results_storage, data.ingestion
Dependencies: redis (streams), sqlalchemy, app.contracts.tasks, app.contracts.events

Tests required (tests/unit/orchestration/test_result_routing.py):
  - test_result_routing: output → step binding
  - test_result_routing: result persistence trigger
  - test_result_routing: data pipeline handoff
"""
from __future__ import annotations


class ResultRouting:
    """Implementation target for orchestration/result_routing. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("orchestration/result_routing is not implemented yet (phase 1 skeleton)")
