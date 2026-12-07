"""
Component: Authorization  (core/authorization)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Role/permission checks (RBAC) scoped per project/case.

To be developed in this file:
  - Permission model
  - Policy evaluation dependency for routes

Inputs:  Principal, resource, action
Outputs: Allow/deny decision
Connects to: security.access_control, audit_logging
Dependencies: fastapi, sqlalchemy[asyncio], asyncpg, pydantic, app.contracts

Tests required (tests/unit/core/test_authorization.py):
  - test_authorization: permission model
  - test_authorization: policy evaluation dependency for routes
"""
from __future__ import annotations


class Authorization:
    """Implementation target for core/authorization. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("core/authorization is not implemented yet (phase 1 skeleton)")
