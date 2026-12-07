"""
Component: DnsConfiguration  (network/dns_configuration)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  DNS resolver settings for platform and containers.

To be developed in this file:
  - Resolver config

Inputs:  Config
Outputs: Resolver settings
Connects to: docker_runtime
Dependencies: httpx, app.security, app.monitoring

Tests required (tests/unit/network/test_dns_configuration.py):
  - test_dns_configuration: resolver config
"""
from __future__ import annotations


class DnsConfiguration:
    """Implementation target for network/dns_configuration. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("network/dns_configuration is not implemented yet (phase 1 skeleton)")
