"""
Component: Authentication  (core/authentication)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Verifies identity: local accounts (argon2 passwords) and session tokens.

To be developed in this file:
  - Login/logout endpoints
  - Password hashing
  - Token issuance via security.sessions

Inputs:  Credentials
Outputs: Principal
Connects to: security.sessions, user_management
Dependencies: fastapi, sqlalchemy[asyncio], asyncpg, pydantic, app.contracts

Tests required (tests/unit/core/test_authentication.py):
  - test_authentication: login/logout endpoints
  - test_authentication: password hashing
  - test_authentication: token issuance via security.sessions
"""
from __future__ import annotations


class Authentication:
    """Implementation target for core/authentication. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("core/authentication is not implemented yet (phase 1 skeleton)")
