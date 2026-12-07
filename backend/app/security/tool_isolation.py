"""
Component: ToolIsolation  (security/tool_isolation)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Isolation levels: container (default), venv+restricted env, none (trusted).

To be developed in this file:
  - Isolation profiles

Inputs:  Manifest
Outputs: Runtime constraints
Connects to: runtime
Dependencies: cryptography (AES-GCM / Fernet), argon2-cffi, app.storage.database

Tests required (tests/unit/security/test_tool_isolation.py):
  - test_tool_isolation: isolation profiles
"""
from __future__ import annotations


class ToolIsolation:
    """Implementation target for security/tool_isolation. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("security/tool_isolation is not implemented yet (phase 1 skeleton)")
