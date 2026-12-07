"""
Component: EvidenceManagement  (intelligence/evidence_management)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Evidence items with hashes, chain of custody, and attachments.

To be developed in this file:
  - Evidence API
  - Custody log

Inputs:  Files / artifacts
Outputs: Evidence records
Connects to: storage.evidence_storage
Dependencies: sqlalchemy, PostgreSQL full-text (tsvector), app.contracts.entities

Tests required (tests/unit/intelligence/test_evidence_management.py):
  - test_evidence_management: evidence api
  - test_evidence_management: custody log
"""
from __future__ import annotations


class EvidenceManagement:
    """Implementation target for intelligence/evidence_management. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("intelligence/evidence_management is not implemented yet (phase 1 skeleton)")
