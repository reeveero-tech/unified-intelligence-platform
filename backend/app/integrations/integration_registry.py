"""
Component: IntegrationRegistry (integrations/integration_registry)
Status: IMPLEMENTED (phase 7): manifest adapter.type -> adapter instance. Implemented: `cli` (argv + process
runtime), `http_api` (allowlisted HTTPS calls), `mcp` (stdio JSON-RPC), `service` (supervised local HTTP service).
`docker` stays refused with a clear error (no container runtime on this host).
"""
from __future__ import annotations

from app.integrations.cli_adapter import CliAdapter
from app.integrations.http_api_adapter import HttpApiAdapter
from app.integrations.mcp_adapter import McpAdapter
from app.integrations.service_adapter import ServiceAdapter

ADAPTERS = {"cli": CliAdapter(), "http_api": HttpApiAdapter(), "mcp": McpAdapter(), "service": ServiceAdapter()}


def get_adapter(adapter_type: str):
    try:
        return ADAPTERS[adapter_type]
    except KeyError:
        raise LookupError(f"adapter type {adapter_type!r} not implemented") from None
