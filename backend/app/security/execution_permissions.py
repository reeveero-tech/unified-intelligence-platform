"""
Component: ExecutionPermissions  (security/execution_permissions)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Who may run which tools with which inputs/secrets.

To be developed in this file:
  - Permission checks at submit

Inputs:  Principal + tool
Outputs: Decision
Connects to: orchestration.orchestrator
Dependencies: cryptography (AES-GCM / Fernet), argon2-cffi, app.storage.database

Tests required (tests/unit/security/test_execution_permissions.py):
  - test_execution_permissions: permission checks at submit
"""
from __future__ import annotations


class ExecutionPermissions:
    """Implementation target for security/execution_permissions. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("security/execution_permissions is not implemented yet (phase 1 skeleton)")
