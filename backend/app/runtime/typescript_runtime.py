"""
Component: TypescriptRuntime  (runtime/typescript_runtime)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Runs TypeScript tools via compiled output or tsx.

To be developed in this file:
  - Build step
  - Execution

Inputs:  RuntimeSpec
Outputs: ProcessOutcome
Connects to: node_runtime
Dependencies: asyncio subprocess, docker SDK (docker-py), app.contracts.runtime

Tests required (tests/unit/runtime/test_typescript_runtime.py):
  - test_typescript_runtime: build step
  - test_typescript_runtime: execution
"""
from __future__ import annotations


class TypescriptRuntime:
    """Implementation target for runtime/typescript_runtime. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("runtime/typescript_runtime is not implemented yet (phase 1 skeleton)")
