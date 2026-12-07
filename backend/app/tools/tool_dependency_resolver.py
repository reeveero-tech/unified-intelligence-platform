"""
Component: ToolDependencyResolver  (tools/tool_dependency_resolver)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Resolves system/runtime dependencies and detects conflicts.

To be developed in this file:
  - Requirement parsing
  - Conflict detection
  - Env selection

Inputs:  Manifest dependencies
Outputs: Resolution plan
Connects to: tool_installation_manager
Dependencies: pydantic, jsonschema, packaging (versions), app.contracts.manifest

Tests required (tests/unit/tools/test_tool_dependency_resolver.py):
  - test_tool_dependency_resolver: requirement parsing
  - test_tool_dependency_resolver: conflict detection
  - test_tool_dependency_resolver: env selection
"""
from __future__ import annotations


class ToolDependencyResolver:
    """Implementation target for tools/tool_dependency_resolver. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("tools/tool_dependency_resolver is not implemented yet (phase 1 skeleton)")
