"""
Component: Validation  (data/validation)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Schema validation of normalized records; quarantines invalid data.

To be developed in this file:
  - Validators
  - Quarantine store

Inputs:  Normalized records
Outputs: Valid / rejected
Connects to: transformation
Dependencies: pydantic, app.contracts.entities, app.storage

Tests required (tests/unit/data/test_validation.py):
  - test_validation: validators
  - test_validation: quarantine store
"""
from __future__ import annotations


class Validation:
    """Implementation target for data/validation. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("data/validation is not implemented yet (phase 1 skeleton)")
