"""
Component: CaseManagement  (core/case_management)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Cases inside projects; status, assignees, tags.

To be developed in this file:
  - Case CRUD
  - Status lifecycle

Inputs:  Case commands
Outputs: Case records
Connects to: investigation_management
Dependencies: fastapi, sqlalchemy[asyncio], asyncpg, pydantic, app.contracts

Tests required (tests/unit/core/test_case_management.py):
  - test_case_management: case crud
  - test_case_management: status lifecycle
"""
from __future__ import annotations


class CaseManagement:
    """Implementation target for core/case_management. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("core/case_management is not implemented yet (phase 1 skeleton)")
