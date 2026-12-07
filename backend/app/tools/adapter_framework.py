"""
Component: AdapterFramework  (tools/adapter_framework)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Base classes and lifecycle for adapters implementing contracts.adapter.ToolAdapter.

To be developed in this file:
  - Base adapter
  - Adapter context
  - Error mapping

Inputs:  Manifest + config
Outputs: Adapter instance
Connects to: integrations.*
Dependencies: pydantic, jsonschema, packaging (versions), app.contracts.manifest

Tests required (tests/unit/tools/test_adapter_framework.py):
  - test_adapter_framework: base adapter
  - test_adapter_framework: adapter context
  - test_adapter_framework: error mapping
"""
from __future__ import annotations


class AdapterFramework:
    """Implementation target for tools/adapter_framework. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("tools/adapter_framework is not implemented yet (phase 1 skeleton)")
