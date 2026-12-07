"""
Component: ToolLifecycleManager  (tools/tool_lifecycle_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Lifecycle states: registered→installed→verified→enabled→disabled→removed.

To be developed in this file:
  - State machine
  - Transition guards

Inputs:  Lifecycle commands
Outputs: Tool status
Connects to: installation, health_checker
Dependencies: pydantic, jsonschema, packaging (versions), app.contracts.manifest

Tests required (tests/unit/tools/test_tool_lifecycle_manager.py):
  - test_tool_lifecycle_manager: state machine
  - test_tool_lifecycle_manager: transition guards
"""
from __future__ import annotations


class ToolLifecycleManager:
    """Implementation target for tools/tool_lifecycle_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("tools/tool_lifecycle_manager is not implemented yet (phase 1 skeleton)")
