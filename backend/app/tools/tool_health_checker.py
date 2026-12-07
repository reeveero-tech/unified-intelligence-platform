"""
Component: ToolHealthChecker  (tools/tool_health_checker)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Runs manifest-declared health checks (version cmd, HTTP ping, container status).

To be developed in this file:
  - Health probes
  - Scheduled checks

Inputs:  Manifest health spec
Outputs: HealthStatus
Connects to: monitoring.service_health
Dependencies: pydantic, jsonschema, packaging (versions), app.contracts.manifest

Tests required (tests/unit/tools/test_tool_health_checker.py):
  - test_tool_health_checker: health probes
  - test_tool_health_checker: scheduled checks
"""
from __future__ import annotations


class ToolHealthChecker:
    """Implementation target for tools/tool_health_checker. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("tools/tool_health_checker is not implemented yet (phase 1 skeleton)")
