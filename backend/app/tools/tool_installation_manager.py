"""
Component: ToolInstallationManager  (tools/tool_installation_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Installs a tool per manifest install method (pip/venv, npm, docker build/pull, binary, git).

To be developed in this file:
  - Install plans per method
  - Isolated envs under runtime/envs
  - Install logs

Inputs:  Manifest
Outputs: Install result
Connects to: tool_runtime, dependency_resolver
Dependencies: pydantic, jsonschema, packaging (versions), app.contracts.manifest

Tests required (tests/unit/tools/test_tool_installation_manager.py):
  - test_tool_installation_manager: install plans per method
  - test_tool_installation_manager: isolated envs under runtime/envs
  - test_tool_installation_manager: install logs
"""
from __future__ import annotations


class ToolInstallationManager:
    """Implementation target for tools/tool_installation_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("tools/tool_installation_manager is not implemented yet (phase 1 skeleton)")
