"""
Component: HttpApiAdapter  (integrations/http_api_adapter)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Adapter for tools exposing HTTP APIs (local services or remote).

To be developed in this file:
  - Request templating
  - Response mapping

Inputs:  TaskEnvelope
Outputs: ToolResult
Connects to: network.http_client_manager
Dependencies: httpx, docker SDK, app.contracts.adapter, app.contracts.results

Tests required (tests/unit/integrations/test_http_api_adapter.py):
  - test_http_api_adapter: request templating
  - test_http_api_adapter: response mapping
"""
from __future__ import annotations


class HttpApiAdapter:
    """Implementation target for integrations/http_api_adapter. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("integrations/http_api_adapter is not implemented yet (phase 1 skeleton)")
