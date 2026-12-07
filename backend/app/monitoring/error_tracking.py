"""
Component: ErrorTracking  (monitoring/error_tracking)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Error aggregation and grouping (local, no external SaaS by default).

To be developed in this file:
  - Error fingerprinting
  - Error table

Inputs:  Exceptions
Outputs: Error groups
Connects to: application_logging
Dependencies: structlog, psutil, app.core.events

Tests required (tests/unit/monitoring/test_error_tracking.py):
  - test_error_tracking: error fingerprinting
  - test_error_tracking: error table
"""
from __future__ import annotations


class ErrorTracking:
    """Implementation target for monitoring/error_tracking. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("monitoring/error_tracking is not implemented yet (phase 1 skeleton)")
