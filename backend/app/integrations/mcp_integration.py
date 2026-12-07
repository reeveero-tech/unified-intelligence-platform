"""
Component: McpIntegration  (integrations/mcp_integration)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Model Context Protocol client: exposes MCP servers' tools as platform tools.

To be developed in this file:
  - MCP client (stdio/http)
  - Tool discovery to manifests

Inputs:  MCP server config
Outputs: ToolResult
Connects to: tools.tool_registry
Dependencies: httpx, docker SDK, app.contracts.adapter, app.contracts.results

Tests required (tests/unit/integrations/test_mcp_integration.py):
  - test_mcp_integration: mcp client (stdio/http)
  - test_mcp_integration: tool discovery to manifests
"""
from __future__ import annotations


class McpIntegration:
    """Implementation target for integrations/mcp_integration. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("integrations/mcp_integration is not implemented yet (phase 1 skeleton)")
