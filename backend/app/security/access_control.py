"""
Component: AccessControl  (security/access_control)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Permission catalog and role definitions.

To be developed in this file:
  - Permission catalog

Inputs:  Roles
Outputs: Policies
Connects to: core.authorization
Dependencies: cryptography (AES-GCM / Fernet), argon2-cffi, app.storage.database

Tests required (tests/unit/security/test_access_control.py):
  - test_access_control: permission catalog
"""
from __future__ import annotations


class AccessControl:
    """Implementation target for security/access_control. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("security/access_control is not implemented yet (phase 1 skeleton)")
