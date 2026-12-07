"""
Component: UserManagement  (core/user_management)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  CRUD for users, roles and memberships.

To be developed in this file:
  - User CRUD
  - Role assignment
  - Project membership

Inputs:  User commands
Outputs: User records
Connects to: authentication, authorization
Dependencies: fastapi, sqlalchemy[asyncio], asyncpg, pydantic, app.contracts

Tests required (tests/unit/core/test_user_management.py):
  - test_user_management: user crud
  - test_user_management: role assignment
  - test_user_management: project membership
"""
from __future__ import annotations


class UserManagement:
    """Implementation target for core/user_management. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("core/user_management is not implemented yet (phase 1 skeleton)")
