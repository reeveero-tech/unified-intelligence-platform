"""
Component: BrowserExtensionIntegration  (integrations/browser_extension_integration)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Receives data pushed from companion browser extensions via authenticated endpoint.

To be developed in this file:
  - Ingest endpoint
  - Extension pairing tokens

Inputs:  Extension payloads
Outputs: Ingestion records
Connects to: data.ingestion, security.sessions
Dependencies: httpx, docker SDK, app.contracts.adapter, app.contracts.results

Tests required (tests/unit/integrations/test_browser_extension_integration.py):
  - test_browser_extension_integration: ingest endpoint
  - test_browser_extension_integration: extension pairing tokens
"""
from __future__ import annotations


class BrowserExtensionIntegration:
    """Implementation target for integrations/browser_extension_integration. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("integrations/browser_extension_integration is not implemented yet (phase 1 skeleton)")
