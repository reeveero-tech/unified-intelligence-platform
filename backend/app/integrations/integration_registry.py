"""
Component: IntegrationRegistry  (integrations/integration_registry)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Registry of adapter types and their capabilities.

To be developed in this file:
  - Adapter type catalog

Inputs:  Plugin bindings
Outputs: Adapter lookup
Connects to: tools.plugin_manager
Dependencies: httpx, docker SDK, app.contracts.adapter, app.contracts.results

Tests required (tests/unit/integrations/test_integration_registry.py):
  - test_integration_registry: adapter type catalog
"""
from __future__ import annotations


class IntegrationRegistry:
    """Implementation target for integrations/integration_registry. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("integrations/integration_registry is not implemented yet (phase 1 skeleton)")
