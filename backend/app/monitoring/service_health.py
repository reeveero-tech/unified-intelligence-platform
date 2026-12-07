"""
Component: ServiceHealth  (monitoring/service_health)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Health endpoint aggregating DB, Redis, workers, tools.

To be developed in this file:
  - /health and /ready

Inputs:  Probes
Outputs: Health report
Connects to: tools.tool_health_checker
Dependencies: structlog, psutil, app.core.events

Tests required (tests/unit/monitoring/test_service_health.py):
  - test_service_health: /health and /ready
"""
from __future__ import annotations


class ServiceHealth:
    """Implementation target for monitoring/service_health. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("monitoring/service_health is not implemented yet (phase 1 skeleton)")
