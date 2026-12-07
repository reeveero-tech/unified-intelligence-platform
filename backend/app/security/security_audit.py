"""
Component: SecurityAudit  (security/security_audit)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Security-specific audit (logins, secret access, policy changes).

To be developed in this file:
  - Security events

Inputs:  Events
Outputs: Audit rows
Connects to: core.audit_logging
Dependencies: cryptography (AES-GCM / Fernet), argon2-cffi, app.storage.database

Tests required (tests/unit/security/test_security_audit.py):
  - test_security_audit: security events
"""
from __future__ import annotations


class SecurityAudit:
    """Implementation target for security/security_audit. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("security/security_audit is not implemented yet (phase 1 skeleton)")
