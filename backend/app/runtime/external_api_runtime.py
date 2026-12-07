"""
Component: ExternalApiRuntime  (runtime/external_api_runtime)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Executes calls against external APIs (no local process).

To be developed in this file:
  - Request execution via network.http_client_manager

Inputs:  RuntimeSpec
Outputs: ProcessOutcome
Connects to: network
Dependencies: asyncio subprocess, docker SDK (docker-py), app.contracts.runtime

Tests required (tests/unit/runtime/test_external_api_runtime.py):
  - test_external_api_runtime: request execution via network.http_client_manager
"""
from __future__ import annotations


class ExternalApiRuntime:
    """Implementation target for runtime/external_api_runtime. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("runtime/external_api_runtime is not implemented yet (phase 1 skeleton)")
