"""
Component: NetworkAccessPolicies  (security/network_access_policies)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Per-tool egress allowlists derived from manifest network section.

To be developed in this file:
  - Policy compile to docker networks/proxy rules

Inputs:  Manifest
Outputs: Policies
Connects to: network_manager
Dependencies: cryptography (AES-GCM / Fernet), argon2-cffi, app.storage.database

Tests required (tests/unit/security/test_network_access_policies.py):
  - test_network_access_policies: policy compile to docker networks/proxy rules
"""
from __future__ import annotations


class NetworkAccessPolicies:
    """Implementation target for security/network_access_policies. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("security/network_access_policies is not implemented yet (phase 1 skeleton)")
