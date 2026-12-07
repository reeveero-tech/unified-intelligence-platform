"""
Component: ResourceMonitoring  (monitoring/resource_monitoring)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Aggregates CPU, memory and disk metrics.

To be developed in this file:
  - Collector loop

Inputs:  psutil/docker stats
Outputs: Metrics
Connects to: cpu/memory/disk monitors
Dependencies: structlog, psutil, app.core.events

Tests required (tests/unit/monitoring/test_resource_monitoring.py):
  - test_resource_monitoring: collector loop
"""
from __future__ import annotations


class ResourceMonitoring:
    """Implementation target for monitoring/resource_monitoring. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("monitoring/resource_monitoring is not implemented yet (phase 1 skeleton)")
