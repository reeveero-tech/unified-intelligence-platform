"""
Component: Transformation  (data/transformation)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Declarative transforms between record shapes.

To be developed in this file:
  - Transform registry

Inputs:  Valid records
Outputs: Transformed records
Connects to: entity_extraction
Dependencies: pydantic, app.contracts.entities, app.storage

Tests required (tests/unit/data/test_transformation.py):
  - test_transformation: transform registry
"""
from __future__ import annotations


class Transformation:
    """Implementation target for data/transformation. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("data/transformation is not implemented yet (phase 1 skeleton)")
