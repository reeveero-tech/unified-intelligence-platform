"""
Component: InvestigationStorage  (storage/investigation_storage)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Repositories for projects/cases/investigations tables.

To be developed in this file:
  - Repositories

Inputs:  Domain objects
Outputs: Rows
Connects to: core
Dependencies: sqlalchemy, asyncpg, redis, local filesystem (pathlib)

Tests required (tests/unit/storage/test_investigation_storage.py):
  - test_investigation_storage: repositories
"""
from __future__ import annotations


class InvestigationStorage:
    """Implementation target for storage/investigation_storage. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("storage/investigation_storage is not implemented yet (phase 1 skeleton)")
