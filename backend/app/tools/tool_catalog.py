"""
Component: ToolCatalog  (tools/tool_catalog)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Searchable catalog for UI: categories, capabilities, status.

To be developed in this file:
  - Catalog queries
  - Facets (category, language, status)

Inputs:  Query
Outputs: Catalog pages
Connects to: frontend ToolCenter, workflow_designer
Dependencies: pydantic, jsonschema, packaging (versions), app.contracts.manifest

Tests required (tests/unit/tools/test_tool_catalog.py):
  - test_tool_catalog: catalog queries
  - test_tool_catalog: facets (category, language, status)
"""
from __future__ import annotations


class ToolCatalog:
    """Implementation target for tools/tool_catalog. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("tools/tool_catalog is not implemented yet (phase 1 skeleton)")
