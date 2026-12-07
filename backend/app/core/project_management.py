"""
Component: ProjectManagement  (core/project_management)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Projects = top-level workspace grouping cases, tools and workflows.

To be developed in this file:
  - Project CRUD
  - Project-level settings

Inputs:  Project commands
Outputs: Project records
Connects to: case_management, authorization
Dependencies: fastapi, sqlalchemy[asyncio], asyncpg, pydantic, app.contracts

Tests required (tests/unit/core/test_project_management.py):
  - test_project_management: project crud
  - test_project_management: project-level settings
"""
from __future__ import annotations


class ProjectManagement:
    """Implementation target for core/project_management. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("core/project_management is not implemented yet (phase 1 skeleton)")
