"""
Component: EntityManagement  (intelligence/entity_management)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Entity CRUD, tagging, notes, analyst overrides.

To be developed in this file:
  - Entity API

Inputs:  Entity commands
Outputs: Entities
Connects to: data.entity_resolution
Dependencies: sqlalchemy, PostgreSQL full-text (tsvector), app.contracts.entities

Tests required (tests/unit/intelligence/test_entity_management.py):
  - test_entity_management: entity api
"""
from __future__ import annotations


class EntityManagement:
    """Implementation target for intelligence/entity_management. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("intelligence/entity_management is not implemented yet (phase 1 skeleton)")
