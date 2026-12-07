"""
Component: KeyManagement  (security/key_management)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Master key loading (env/file), rotation, backup escrow.

To be developed in this file:
  - Key loading
  - Rotation

Inputs:  Key material
Outputs: Keys
Connects to: encryption_manager, storage.backup_system
Dependencies: cryptography (AES-GCM / Fernet), argon2-cffi, app.storage.database

Tests required (tests/unit/security/test_key_management.py):
  - test_key_management: key loading
  - test_key_management: rotation
"""
from __future__ import annotations


class KeyManagement:
    """Implementation target for security/key_management. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("security/key_management is not implemented yet (phase 1 skeleton)")
