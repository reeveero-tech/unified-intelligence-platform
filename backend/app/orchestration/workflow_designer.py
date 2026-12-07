"""
Component: WorkflowDesigner  (orchestration/workflow_designer)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Backend for the UI designer: validate/save/version workflow definitions.

To be developed in this file:
  - Definition validation
  - Versioned storage
  - Step palette from tool catalog

Inputs:  Designer payloads
Outputs: WorkflowDefinition
Connects to: tools.tool_catalog, workflow_engine
Dependencies: redis (streams), sqlalchemy, app.contracts.tasks, app.contracts.events

Tests required (tests/unit/orchestration/test_workflow_designer.py):
  - test_workflow_designer: definition validation
  - test_workflow_designer: versioned storage
  - test_workflow_designer: step palette from tool catalog
"""
from __future__ import annotations


class WorkflowDesigner:
    """Implementation target for orchestration/workflow_designer. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("orchestration/workflow_designer is not implemented yet (phase 1 skeleton)")
