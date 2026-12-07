"""
Component: SearchIndex  (storage/search_index)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Maintains PostgreSQL FTS columns/indexes; external engine deferred (ADR-0007).

To be developed in this file:
  - Index maintenance

Inputs:  Records
Outputs: Indexed docs
Connects to: intelligence.search_engine
Dependencies: sqlalchemy, asyncpg, redis, local filesystem (pathlib)

Tests required (tests/unit/storage/test_search_index.py):
  - test_search_index: index maintenance
"""
from __future__ import annotations


class SearchIndex:
    """Implementation target for storage/search_index. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("storage/search_index is not implemented yet (phase 1 skeleton)")
