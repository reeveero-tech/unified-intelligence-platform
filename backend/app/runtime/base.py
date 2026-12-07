"""
Component: Base  (runtime/base)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Abstract runtime driver contract implementation helpers (process spawn, IO capture, limits).

To be developed in this file:
  - Process supervisor
  - stdout/stderr capture
  - Resource limits

Inputs:  RuntimeSpec
Outputs: ProcessOutcome
Connects to: contracts.runtime
Dependencies: asyncio subprocess, docker SDK (docker-py), app.contracts.runtime

Tests required (tests/unit/runtime/test_base.py):
  - test_base: process supervisor
  - test_base: stdout/stderr capture
  - test_base: resource limits
"""
from __future__ import annotations


class Base:
    """Implementation target for runtime/base. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("runtime/base is not implemented yet (phase 1 skeleton)")
