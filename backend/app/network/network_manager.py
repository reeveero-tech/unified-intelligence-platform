"""
Component: NetworkManager  (network/network_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Central policy point for all outbound traffic from platform and tools.

To be developed in this file:
  - Destination policy lookup
  - Mode enforcement

Inputs:  Requests
Outputs: Allowed/denied
Connects to: security.network_access_policies
Dependencies: httpx, app.security, app.monitoring

Tests required (tests/unit/network/test_network_manager.py):
  - test_network_manager: destination policy lookup
  - test_network_manager: mode enforcement
"""
from __future__ import annotations


class NetworkManager:
    """Implementation target for network/network_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("network/network_manager is not implemented yet (phase 1 skeleton)")
