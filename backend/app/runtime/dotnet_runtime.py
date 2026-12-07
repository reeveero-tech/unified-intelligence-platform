"""
Component: DotnetRuntime  (runtime/dotnet_runtime)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Runs .NET tools (dotnet run / published binaries).

To be developed in this file:
  - SDK selection
  - Execution

Inputs:  RuntimeSpec
Outputs: ProcessOutcome
Connects to: base
Dependencies: asyncio subprocess, docker SDK (docker-py), app.contracts.runtime

Tests required (tests/unit/runtime/test_dotnet_runtime.py):
  - test_dotnet_runtime: sdk selection
  - test_dotnet_runtime: execution
"""
from __future__ import annotations


class DotnetRuntime:
    """Implementation target for runtime/dotnet_runtime. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("runtime/dotnet_runtime is not implemented yet (phase 1 skeleton)")
