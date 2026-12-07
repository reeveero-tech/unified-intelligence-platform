"""
Component: EntityResolution  (data/entity_resolution)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Merges candidates into canonical entities with confidence scores.

To be developed in this file:
  - Matching rules
  - Merge/split with history

Inputs:  Candidates
Outputs: Entities
Connects to: intelligence.entity_management
Dependencies: pydantic, app.contracts.entities, app.storage

Tests required (tests/unit/data/test_entity_resolution.py):
  - test_entity_resolution: matching rules
  - test_entity_resolution: merge/split with history
"""
from __future__ import annotations


class EntityResolution:
    """Implementation target for data/entity_resolution. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("data/entity_resolution is not implemented yet (phase 1 skeleton)")
