"""
Component: JavaRuntime  (runtime/java_runtime)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Runs Java tools (JAR / Maven / Gradle builds).

To be developed in this file:
  - JDK selection
  - JAR execution

Inputs:  RuntimeSpec
Outputs: ProcessOutcome
Connects to: base
Dependencies: asyncio subprocess, docker SDK (docker-py), app.contracts.runtime

Tests required (tests/unit/runtime/test_java_runtime.py):
  - test_java_runtime: jdk selection
  - test_java_runtime: jar execution
"""
from __future__ import annotations


class JavaRuntime:
    """Implementation target for runtime/java_runtime. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("runtime/java_runtime is not implemented yet (phase 1 skeleton)")
