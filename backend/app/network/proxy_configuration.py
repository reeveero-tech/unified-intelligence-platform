"""
Component: ProxyConfiguration  (network/proxy_configuration)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Proxy profiles (HTTP/SOCKS, per-tool assignment).

To be developed in this file:
  - Proxy profiles

Inputs:  Config
Outputs: Proxy settings
Connects to: http_client_manager, docker_runtime
Dependencies: httpx, app.security, app.monitoring

Tests required (tests/unit/network/test_proxy_configuration.py):
  - test_proxy_configuration: proxy profiles
"""
from __future__ import annotations


class ProxyConfiguration:
    """Implementation target for network/proxy_configuration. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("network/proxy_configuration is not implemented yet (phase 1 skeleton)")
