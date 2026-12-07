"""
Component: ExternalServiceConnectors  (integrations/external_service_connectors)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Connectors for third-party APIs declared in manifests (auth, quotas).

To be developed in this file:
  - Connector base
  - Quota tracking

Inputs:  Connector config
Outputs: ToolResult
Connects to: network.external_api_manager
Dependencies: httpx, docker SDK, app.contracts.adapter, app.contracts.results

Tests required (tests/unit/integrations/test_external_service_connectors.py):
  - test_external_service_connectors: connector base
  - test_external_service_connectors: quota tracking
"""
from __future__ import annotations


class ExternalServiceConnectors:
    """Implementation target for integrations/external_service_connectors. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("integrations/external_service_connectors is not implemented yet (phase 1 skeleton)")
