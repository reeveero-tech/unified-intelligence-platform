"""
Component: ServiceAdapter  (integrations/service_adapter)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Adapter for continuously running services (submit job, poll status).

To be developed in this file:
  - Job submission
  - Polling

Inputs:  TaskEnvelope
Outputs: ToolResult
Connects to: runtime.webapp_runtime
Dependencies: httpx, docker SDK, app.contracts.adapter, app.contracts.results

Tests required (tests/unit/integrations/test_service_adapter.py):
  - test_service_adapter: job submission
  - test_service_adapter: polling
"""
from __future__ import annotations


class ServiceAdapter:
    """Implementation target for integrations/service_adapter. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("integrations/service_adapter is not implemented yet (phase 1 skeleton)")
