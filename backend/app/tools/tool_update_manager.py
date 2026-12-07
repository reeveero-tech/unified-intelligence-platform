"""
Component: ToolUpdateManager  (tools/tool_update_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Checks upstream for new versions and performs controlled updates with rollback.

To be developed in this file:
  - Upstream check
  - Update + rollback

Inputs:  Manifest source
Outputs: Update result
Connects to: version_manager, sources
Dependencies: pydantic, jsonschema, packaging (versions), app.contracts.manifest

Tests required (tests/unit/tools/test_tool_update_manager.py):
  - test_tool_update_manager: upstream check
  - test_tool_update_manager: update + rollback
"""
from __future__ import annotations


class ToolUpdateManager:
    """Implementation target for tools/tool_update_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("tools/tool_update_manager is not implemented yet (phase 1 skeleton)")
