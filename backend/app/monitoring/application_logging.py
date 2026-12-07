"""
Component: ApplicationLogging  (monitoring/application_logging)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Structured JSON logging configuration.

To be developed in this file:
  - structlog config
  - Correlation ids

Inputs:  Log calls
Outputs: JSON logs
Connects to: all
Dependencies: structlog, psutil, app.core.events

Tests required (tests/unit/monitoring/test_application_logging.py):
  - test_application_logging: structlog config
  - test_application_logging: correlation ids
"""
from __future__ import annotations


class ApplicationLogging:
    """Implementation target for monitoring/application_logging. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("monitoring/application_logging is not implemented yet (phase 1 skeleton)")
