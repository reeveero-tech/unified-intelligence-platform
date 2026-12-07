"""
Component: Ingestion  (data/ingestion)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Entry point for all data entering the analytic store (tool results, uploads, extension pushes).

To be developed in this file:
  - Ingest API
  - Provenance stamping

Inputs:  ResultEnvelope / uploads
Outputs: Raw records
Connects to: provenance, normalization
Dependencies: pydantic, app.contracts.entities, app.storage

Tests required (tests/unit/data/test_ingestion.py):
  - test_ingestion: ingest api
  - test_ingestion: provenance stamping
"""
from __future__ import annotations


class Ingestion:
    """Implementation target for data/ingestion. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("data/ingestion is not implemented yet (phase 1 skeleton)")
