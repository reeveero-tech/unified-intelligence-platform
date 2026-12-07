"""
Component: Normalization  (data/normalization)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Normalizes values (emails, phones E.164, URLs, usernames, timestamps UTC).

To be developed in this file:
  - Normalizers per type

Inputs:  Raw records
Outputs: Normalized records
Connects to: validation
Dependencies: pydantic, app.contracts.entities, app.storage

Tests required (tests/unit/data/test_normalization.py):
  - test_normalization: normalizers per type
"""
from __future__ import annotations


class Normalization:
    """Implementation target for data/normalization. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("data/normalization is not implemented yet (phase 1 skeleton)")
