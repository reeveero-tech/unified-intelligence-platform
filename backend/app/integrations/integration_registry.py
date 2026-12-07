"""
Component: IntegrationRegistry (integrations/integration_registry)
Status: IMPLEMENTED (phase 1): maps manifest adapter.type -> adapter instance. Only `cli` exists in phase 1;
http_api/docker/service/mcp adapters remain specifications and are rejected with a clear error.
"""
from __future__ import annotations

from app.integrations.cli_adapter import CliAdapter

ADAPTERS = {"cli": CliAdapter()}


def get_adapter(adapter_type: str):
    try:
        return ADAPTERS[adapter_type]
    except KeyError:
        raise LookupError(f"adapter type {adapter_type!r} not implemented") from None
