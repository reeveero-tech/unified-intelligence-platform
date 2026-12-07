"""
Component: WorkflowEngine  (orchestration/workflow_engine)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Interprets workflow definitions (DAG of steps with input bindings).

To be developed in this file:
  - DAG model
  - Step input binding resolution
  - Conditional steps

Inputs:  WorkflowDefinition
Outputs: TaskGraph
Connects to: orchestrator, result_routing
Dependencies: redis (streams), sqlalchemy, app.contracts.tasks, app.contracts.events

Tests required (tests/unit/orchestration/test_workflow_engine.py):
  - test_workflow_engine: dag model
  - test_workflow_engine: step input binding resolution
  - test_workflow_engine: conditional steps
"""
from __future__ import annotations


class WorkflowEngine:
    """Implementation target for orchestration/workflow_engine. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("orchestration/workflow_engine is not implemented yet (phase 1 skeleton)")
