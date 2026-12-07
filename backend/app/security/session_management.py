"""
Component: SessionManagement  (security/session_management)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Session tokens (opaque, hashed in DB), expiry, revocation.

To be developed in this file:
  - Issue/verify/revoke

Inputs:  Principal
Outputs: Session
Connects to: core.authentication
Dependencies: cryptography (AES-GCM / Fernet), argon2-cffi, app.storage.database

Tests required (tests/unit/security/test_session_management.py):
  - test_session_management: issue/verify/revoke
"""
from __future__ import annotations


class SessionManagement:
    """Implementation target for security/session_management. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("security/session_management is not implemented yet (phase 1 skeleton)")
