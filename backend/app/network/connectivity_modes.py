"""
Component: ConnectivityModes  (network/connectivity_modes)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Offline / Online / Local-first modes; offline blocks all egress.

To be developed in this file:
  - Mode state
  - Enforcement

Inputs:  Mode switch
Outputs: Policy
Connects to: network_manager
Dependencies: httpx, app.security, app.monitoring

Tests required (tests/unit/network/test_connectivity_modes.py):
  - test_connectivity_modes: mode state
  - test_connectivity_modes: enforcement
"""
from __future__ import annotations


class ConnectivityModes:
    """Implementation target for network/connectivity_modes. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("network/connectivity_modes is not implemented yet (phase 1 skeleton)")
