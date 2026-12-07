"""
Component: DockerRuntime  (runtime/docker_runtime)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Runs tools as containers (default isolation boundary).

To be developed in this file:
  - Image pull/build
  - Container run with limits and network policy

Inputs:  RuntimeSpec
Outputs: ProcessOutcome
Connects to: security.network_access_policies
Dependencies: asyncio subprocess, docker SDK (docker-py), app.contracts.runtime

Tests required (tests/unit/runtime/test_docker_runtime.py):
  - test_docker_runtime: image pull/build
  - test_docker_runtime: container run with limits and network policy
"""
from __future__ import annotations


class DockerRuntime:
    """Implementation target for runtime/docker_runtime. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("runtime/docker_runtime is not implemented yet (phase 1 skeleton)")
