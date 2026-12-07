"""
Component: NetworkRequestLogging  (network/network_request_logging)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Logs every outbound request: tool, destination, bytes, status.

To be developed in this file:
  - Request log table
  - Container traffic capture hooks (declared vs observed)

Inputs:  Request events
Outputs: network_requests rows
Connects to: monitoring
Dependencies: httpx, app.security, app.monitoring

Tests required (tests/unit/network/test_network_request_logging.py):
  - test_network_request_logging: request log table
  - test_network_request_logging: container traffic capture hooks (declared vs observed)
"""
from __future__ import annotations


class NetworkRequestLogging:
    """Implementation target for network/network_request_logging. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("network/network_request_logging is not implemented yet (phase 1 skeleton)")
