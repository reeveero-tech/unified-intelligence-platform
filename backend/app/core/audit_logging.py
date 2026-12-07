"""
Component: AuditLogging  (core/audit_logging)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Append-only audit trail of security-relevant and data-changing actions.

To be developed in this file:
  - Audit writer
  - Query API
  - Tamper-evident hash chain

Inputs:  Audit events
Outputs: audit_log rows
Connects to: events, security.security_audit
Dependencies: fastapi, sqlalchemy[asyncio], asyncpg, pydantic, app.contracts

Tests required (tests/unit/core/test_audit_logging.py):
  - test_audit_logging: audit writer
  - test_audit_logging: query api
  - test_audit_logging: tamper-evident hash chain
"""
from __future__ import annotations


class AuditLogging:
    """Implementation target for core/audit_logging. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("core/audit_logging is not implemented yet (phase 1 skeleton)")
