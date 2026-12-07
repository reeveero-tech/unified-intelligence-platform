"""
Component: Database  (storage/database)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Async SQLAlchemy engine/session factory for PostgreSQL; migrations via Alembic.

To be developed in this file:
  - Engine/session
  - Alembic env

Inputs:  DATABASE_URL
Outputs: Sessions
Connects to: all repositories
Dependencies: sqlalchemy, asyncpg, redis, local filesystem (pathlib)

Tests required (tests/unit/storage/test_database.py):
  - test_database: engine/session
  - test_database: alembic env
"""
from __future__ import annotations


class Database:
    """Implementation target for storage/database. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("storage/database is not implemented yet (phase 1 skeleton)")
