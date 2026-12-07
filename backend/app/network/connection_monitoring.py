"""
Component: ConnectionMonitoring  (network/connection_monitoring)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Monitors reachability of declared external destinations.

To be developed in this file:
  - Probes

Inputs:  Destinations
Outputs: Status
Connects to: monitoring.service_health
Dependencies: httpx, app.security, app.monitoring

Tests required (tests/unit/network/test_connection_monitoring.py):
  - test_connection_monitoring: probes
"""
from __future__ import annotations


class ConnectionMonitoring:
    """Implementation target for network/connection_monitoring. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("network/connection_monitoring is not implemented yet (phase 1 skeleton)")
