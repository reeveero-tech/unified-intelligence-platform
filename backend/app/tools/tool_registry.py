"""
Component: ToolRegistry  (tools/tool_registry)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Authoritative registry of installed tools loaded from manifests/.

To be developed in this file:
  - Manifest loading
  - Registry DB sync
  - Lookup by id/capability

Inputs:  tool.manifest.json files
Outputs: ToolRecord
Connects to: tool_catalog, tool_execution_manager
Dependencies: pydantic, jsonschema, packaging (versions), app.contracts.manifest

Tests required (tests/unit/tools/test_tool_registry.py):
  - test_tool_registry: manifest loading
  - test_tool_registry: registry db sync
  - test_tool_registry: lookup by id/capability
"""
from __future__ import annotations


class ToolRegistry:
    """Implementation target for tools/tool_registry. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("tools/tool_registry is not implemented yet (phase 1 skeleton)")
