"""
Component: Versioning  (data/versioning)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Versioned entity/record history (append-only revisions).

To be developed in this file:
  - Revision tables
  - Diff API

Inputs:  Changes
Outputs: Revisions
Connects to: storage.database
Dependencies: pydantic, app.contracts.entities, app.storage

Tests required (tests/unit/data/test_versioning.py):
  - test_versioning: revision tables
  - test_versioning: diff api
"""
from __future__ import annotations


class Versioning:
    """Implementation target for data/versioning. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("data/versioning is not implemented yet (phase 1 skeleton)")
