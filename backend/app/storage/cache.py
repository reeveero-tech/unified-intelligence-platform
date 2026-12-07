"""
Component: Cache  (storage/cache)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Redis cache helpers with namespaced keys and TTLs.

To be developed in this file:
  - Get/set/invalidate

Inputs:  Keys
Outputs: Values
Connects to: network, tools
Dependencies: sqlalchemy, asyncpg, redis, local filesystem (pathlib)

Tests required (tests/unit/storage/test_cache.py):
  - test_cache: get/set/invalidate
"""
from __future__ import annotations


class Cache:
    """Implementation target for storage/cache. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("storage/cache is not implemented yet (phase 1 skeleton)")
