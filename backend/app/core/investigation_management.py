"""
Component: InvestigationManagement  (core/investigation_management)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Investigations: the analytic unit linking tasks, entities, evidence, notes.

To be developed in this file:
  - Investigation CRUD
  - Linking runs/entities/evidence
  - Notes

Inputs:  Investigation commands
Outputs: Investigation records
Connects to: orchestration, intelligence.evidence, intelligence.entities
Dependencies: fastapi, sqlalchemy[asyncio], asyncpg, pydantic, app.contracts

Tests required (tests/unit/core/test_investigation_management.py):
  - test_investigation_management: investigation crud
  - test_investigation_management: linking runs/entities/evidence
  - test_investigation_management: notes
"""
from __future__ import annotations


class InvestigationManagement:
    """Implementation target for core/investigation_management. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("core/investigation_management is not implemented yet (phase 1 skeleton)")
