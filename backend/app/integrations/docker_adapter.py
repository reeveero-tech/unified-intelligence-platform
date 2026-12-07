"""
Component: DockerAdapter  (integrations/docker_adapter)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Adapter for container-packaged tools (mounts, args, output volume).

To be developed in this file:
  - Volume mapping
  - Container args

Inputs:  TaskEnvelope
Outputs: ToolResult
Connects to: runtime.docker_runtime
Dependencies: httpx, docker SDK, app.contracts.adapter, app.contracts.results

Tests required (tests/unit/integrations/test_docker_adapter.py):
  - test_docker_adapter: volume mapping
  - test_docker_adapter: container args
"""
from __future__ import annotations


class DockerAdapter:
    """Implementation target for integrations/docker_adapter. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("integrations/docker_adapter is not implemented yet (phase 1 skeleton)")
