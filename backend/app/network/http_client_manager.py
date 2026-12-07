"""
Component: HttpClientManager  (network/http_client_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Shared httpx clients with proxies, timeouts and logging hooks.

To be developed in this file:
  - Client pool
  - Logging hooks

Inputs:  Request specs
Outputs: Responses
Connects to: network_request_logging
Dependencies: httpx, app.security, app.monitoring

Tests required (tests/unit/network/test_http_client_manager.py):
  - test_http_client_manager: client pool
  - test_http_client_manager: logging hooks
"""
from __future__ import annotations


class HttpClientManager:
    """Implementation target for network/http_client_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("network/http_client_manager is not implemented yet (phase 1 skeleton)")
