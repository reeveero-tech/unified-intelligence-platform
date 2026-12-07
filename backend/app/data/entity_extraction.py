"""
Component: EntityExtraction  (data/entity_extraction)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Extracts typed entities (person, username, email, phone, domain, IP, location, image) from records.

To be developed in this file:
  - Extractors per type

Inputs:  Records
Outputs: Entity candidates
Connects to: entity_resolution
Dependencies: pydantic, app.contracts.entities, app.storage

Tests required (tests/unit/data/test_entity_extraction.py):
  - test_entity_extraction: extractors per type
"""
from __future__ import annotations


class EntityExtraction:
    """Implementation target for data/entity_extraction. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("data/entity_extraction is not implemented yet (phase 1 skeleton)")
