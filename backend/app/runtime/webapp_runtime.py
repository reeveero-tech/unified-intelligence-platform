"""
Component: WebappRuntime  (runtime/webapp_runtime)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Manages long-running web tools (start, port allocation, proxy link).

To be developed in this file:
  - Service start/stop
  - Port allocation
  - Health

Inputs:  RuntimeSpec
Outputs: ServiceHandle
Connects to: monitoring.service_health
Dependencies: asyncio subprocess, docker SDK (docker-py), app.contracts.runtime

Tests required (tests/unit/runtime/test_webapp_runtime.py):
  - test_webapp_runtime: service start/stop
  - test_webapp_runtime: port allocation
  - test_webapp_runtime: health
"""
from __future__ import annotations


class WebappRuntime:
    """Implementation target for runtime/webapp_runtime. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("runtime/webapp_runtime is not implemented yet (phase 1 skeleton)")
