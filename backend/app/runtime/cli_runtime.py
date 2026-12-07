"""
Component: CliRuntime  (runtime/cli_runtime)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Generic binary CLI execution for prebuilt tools.

To be developed in this file:
  - Binary path resolution
  - Execution

Inputs:  RuntimeSpec
Outputs: ProcessOutcome
Connects to: base
Dependencies: asyncio subprocess, docker SDK (docker-py), app.contracts.runtime

Tests required (tests/unit/runtime/test_cli_runtime.py):
  - test_cli_runtime: binary path resolution
  - test_cli_runtime: execution
"""
from __future__ import annotations


class CliRuntime:
    """Implementation target for runtime/cli_runtime. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("runtime/cli_runtime is not implemented yet (phase 1 skeleton)")
