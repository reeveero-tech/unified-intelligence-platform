"""
Component: PluginManager  (tools/plugin_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Discovers adapter plugins (Python entry points) and binds them to tools.

To be developed in this file:
  - Entry-point discovery
  - Plugin API version check

Inputs:  Installed packages
Outputs: Adapter bindings
Connects to: integrations.adapter_framework
Dependencies: pydantic, jsonschema, packaging (versions), app.contracts.manifest

Tests required (tests/unit/tools/test_plugin_manager.py):
  - test_plugin_manager: entry-point discovery
  - test_plugin_manager: plugin api version check
"""
from __future__ import annotations


class PluginManager:
    """Implementation target for tools/plugin_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("tools/plugin_manager is not implemented yet (phase 1 skeleton)")
