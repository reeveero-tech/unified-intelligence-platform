"""
Component: Provenance  (data/provenance)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Tracks origin of every datum: tool, version, run, input, timestamp.

To be developed in this file:
  - Provenance records
  - Lineage queries

Inputs:  Ingest events
Outputs: Lineage graph
Connects to: tools.tool_version_manager
Dependencies: pydantic, app.contracts.entities, app.storage

Tests required (tests/unit/data/test_provenance.py):
  - test_provenance: provenance records
  - test_provenance: lineage queries
"""
from __future__ import annotations


class Provenance:
    """Implementation target for data/provenance. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("data/provenance is not implemented yet (phase 1 skeleton)")
