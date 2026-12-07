"""
Component: Deduplication  (data/deduplication)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Exact and fuzzy dedup of records and artifacts (content hashes).

To be developed in this file:
  - Hashing
  - Fuzzy keys

Inputs:  Records
Outputs: Dedup decisions
Connects to: storage
Dependencies: pydantic, app.contracts.entities, app.storage

Tests required (tests/unit/data/test_deduplication.py):
  - test_deduplication: hashing
  - test_deduplication: fuzzy keys
"""
from __future__ import annotations


class Deduplication:
    """Implementation target for data/deduplication. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("data/deduplication is not implemented yet (phase 1 skeleton)")
