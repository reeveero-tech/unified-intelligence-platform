"""
Component: EvidenceStorage  (storage/evidence_storage)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Write-once evidence store with hash verification.

To be developed in this file:
  - Immutable writes
  - Verify

Inputs:  Evidence bytes
Outputs: EvidenceRef
Connects to: intelligence.evidence_management
Dependencies: sqlalchemy, asyncpg, redis, local filesystem (pathlib)

Tests required (tests/unit/storage/test_evidence_storage.py):
  - test_evidence_storage: immutable writes
  - test_evidence_storage: verify
"""
from __future__ import annotations


class EvidenceStorage:
    """Implementation target for storage/evidence_storage. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("storage/evidence_storage is not implemented yet (phase 1 skeleton)")
