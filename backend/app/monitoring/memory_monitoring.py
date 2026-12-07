"""
Component: MemoryMonitoring  (monitoring/memory_monitoring)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Host and per-container memory usage.

To be developed in this file:
  - Sampling

Inputs:  psutil, docker stats
Outputs: Memory metrics
Connects to: resource_monitoring
Dependencies: structlog, psutil, app.core.events

Tests required (tests/unit/monitoring/test_memory_monitoring.py):
  - test_memory_monitoring: sampling
"""
from __future__ import annotations


class MemoryMonitoring:
    """Implementation target for monitoring/memory_monitoring. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("monitoring/memory_monitoring is not implemented yet (phase 1 skeleton)")
