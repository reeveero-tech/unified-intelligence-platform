"""
Component: ToolVersionManager  (tools/tool_version_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Tracks installed versions, pins, and source provenance (commit/tag).

To be developed in this file:
  - Version records
  - Pinning

Inputs:  Install/update events
Outputs: Version history
Connects to: tool_update_manager
Dependencies: pydantic, jsonschema, packaging (versions), app.contracts.manifest

Tests required (tests/unit/tools/test_tool_version_manager.py):
  - test_tool_version_manager: version records
  - test_tool_version_manager: pinning
"""
from __future__ import annotations


class ToolVersionManager:
    """Implementation target for tools/tool_version_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("tools/tool_version_manager is not implemented yet (phase 1 skeleton)")
