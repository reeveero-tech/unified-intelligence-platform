"""
Component: CpuMonitoring  (monitoring/cpu_monitoring)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Host and per-container CPU usage.

To be developed in this file:
  - Sampling

Inputs:  psutil, docker stats
Outputs: CPU metrics
Connects to: resource_monitoring
Dependencies: structlog, psutil, app.core.events

Tests required (tests/unit/monitoring/test_cpu_monitoring.py):
  - test_cpu_monitoring: sampling
"""
from __future__ import annotations


class CpuMonitoring:
    """Implementation target for monitoring/cpu_monitoring. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("monitoring/cpu_monitoring is not implemented yet (phase 1 skeleton)")
