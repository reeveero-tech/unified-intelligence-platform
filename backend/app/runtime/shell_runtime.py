"""
Component: ShellRuntime  (runtime/shell_runtime)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Runs shell scripts with restricted environment.

To be developed in this file:
  - Env scrubbing
  - Execution

Inputs:  RuntimeSpec
Outputs: ProcessOutcome
Connects to: security.tool_isolation
Dependencies: asyncio subprocess, docker SDK (docker-py), app.contracts.runtime

Tests required (tests/unit/runtime/test_shell_runtime.py):
  - test_shell_runtime: env scrubbing
  - test_shell_runtime: execution
"""
from __future__ import annotations


class ShellRuntime:
    """Implementation target for runtime/shell_runtime. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("runtime/shell_runtime is not implemented yet (phase 1 skeleton)")
