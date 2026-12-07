"""
Component: RelationshipDetection  (data/relationship_detection)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Derives relationships between entities from co-occurrence and tool semantics.

To be developed in this file:
  - Relation rules

Inputs:  Entities + records
Outputs: Relationships
Connects to: intelligence.graph_engine
Dependencies: pydantic, app.contracts.entities, app.storage

Tests required (tests/unit/data/test_relationship_detection.py):
  - test_relationship_detection: relation rules
"""
from __future__ import annotations


class RelationshipDetection:
    """Implementation target for data/relationship_detection. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("data/relationship_detection is not implemented yet (phase 1 skeleton)")
