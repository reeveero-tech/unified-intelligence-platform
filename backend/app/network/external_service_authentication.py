"""
Component: ExternalServiceAuthentication  (network/external_service_authentication)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Auth flows for external services (API keys, OAuth tokens) via secret refs.

To be developed in this file:
  - Credential injection

Inputs:  Secret refs
Outputs: Auth headers
Connects to: security.credential_storage
Dependencies: httpx, app.security, app.monitoring

Tests required (tests/unit/network/test_external_service_authentication.py):
  - test_external_service_authentication: credential injection
"""
from __future__ import annotations


class ExternalServiceAuthentication:
    """Implementation target for network/external_service_authentication. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("network/external_service_authentication is not implemented yet (phase 1 skeleton)")
