"""
Component: DiskMonitoring  (monitoring/disk_monitoring)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Disk usage of data/, collection/, runtime/envs; quota alerts.

To be developed in this file:
  - Usage scan
  - Thresholds

Inputs:  Paths
Outputs: Disk metrics
Connects to: notifications
Dependencies: structlog, psutil, app.core.events

Tests required (tests/unit/monitoring/test_disk_monitoring.py):
  - test_disk_monitoring: usage scan
  - test_disk_monitoring: thresholds
"""
from __future__ import annotations


class DiskMonitoring:
    """Implementation target for monitoring/disk_monitoring. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("monitoring/disk_monitoring is not implemented yet (phase 1 skeleton)")
