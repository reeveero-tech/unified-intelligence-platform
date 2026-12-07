"""
Component: PerformanceMonitoring  (monitoring/performance_monitoring)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Request/task latency metrics.

To be developed in this file:
  - Timing middleware
  - Percentiles

Inputs:  Timings
Outputs: Metrics
Connects to: api_gateway
Dependencies: structlog, psutil, app.core.events

Tests required (tests/unit/monitoring/test_performance_monitoring.py):
  - test_performance_monitoring: timing middleware
  - test_performance_monitoring: percentiles
"""
from __future__ import annotations


class PerformanceMonitoring:
    """Implementation target for monitoring/performance_monitoring. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("monitoring/performance_monitoring is not implemented yet (phase 1 skeleton)")
