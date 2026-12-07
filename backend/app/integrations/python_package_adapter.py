"""
Component: PythonPackageAdapter  (integrations/python_package_adapter)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Calls Python-library tools in their venv through a JSON stdin/stdout shim.

To be developed in this file:
  - Shim protocol
  - Function invocation

Inputs:  TaskEnvelope
Outputs: ToolResult
Connects to: runtime.python_runtime
Dependencies: httpx, docker SDK, app.contracts.adapter, app.contracts.results

Tests required (tests/unit/integrations/test_python_package_adapter.py):
  - test_python_package_adapter: shim protocol
  - test_python_package_adapter: function invocation
"""
from __future__ import annotations


class PythonPackageAdapter:
    """Implementation target for integrations/python_package_adapter. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("integrations/python_package_adapter is not implemented yet (phase 1 skeleton)")
