"""
Component: ExternalApiManager  (network/external_api_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Registry of external APIs, keys (secret refs), quotas.

To be developed in this file:
  - API registry
  - Quota tracking

Inputs:  Calls
Outputs: Quota state
Connects to: security.secrets_manager
Dependencies: httpx, app.security, app.monitoring

Tests required (tests/unit/network/test_external_api_manager.py):
  - test_external_api_manager: api registry
  - test_external_api_manager: quota tracking
"""
from __future__ import annotations


class ExternalApiManager:
    """Implementation target for network/external_api_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("network/external_api_manager is not implemented yet (phase 1 skeleton)")
