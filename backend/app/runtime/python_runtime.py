"""
Component: PythonRuntime  (runtime/python_runtime)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Runs Python tools inside per-tool virtualenvs.

To be developed in this file:
  - venv creation
  - Interpreter resolution

Inputs:  RuntimeSpec
Outputs: ProcessOutcome
Connects to: tool_installation_manager
Dependencies: asyncio subprocess, docker SDK (docker-py), app.contracts.runtime

Tests required (tests/unit/runtime/test_python_runtime.py):
  - test_python_runtime: venv creation
  - test_python_runtime: interpreter resolution
"""
from __future__ import annotations


class PythonRuntime:
    """Implementation target for runtime/python_runtime. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("runtime/python_runtime is not implemented yet (phase 1 skeleton)")
