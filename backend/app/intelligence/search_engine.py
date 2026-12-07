"""
Component: SearchEngine  (intelligence/search_engine)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Unified search across entities, results, evidence using PostgreSQL full-text + trigram.

To be developed in this file:
  - tsvector indexing
  - Query API

Inputs:  Search query
Outputs: Ranked hits
Connects to: storage.search_index
Dependencies: sqlalchemy, PostgreSQL full-text (tsvector), app.contracts.entities

Tests required (tests/unit/intelligence/test_search_engine.py):
  - test_search_engine: tsvector indexing
  - test_search_engine: query api
"""
from __future__ import annotations


class SearchEngine:
    """Implementation target for intelligence/search_engine. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("intelligence/search_engine is not implemented yet (phase 1 skeleton)")
