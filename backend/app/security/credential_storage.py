"""
Component: CredentialStorage  (security/credential_storage)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Encrypted storage table for credentials.

To be developed in this file:
  - Repository

Inputs:  Encrypted blobs
Outputs: Rows
Connects to: secrets_manager
Dependencies: cryptography (AES-GCM / Fernet), argon2-cffi, app.storage.database

Tests required (tests/unit/security/test_credential_storage.py):
  - test_credential_storage: repository
"""
from __future__ import annotations


class CredentialStorage:
    """Implementation target for security/credential_storage. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("security/credential_storage is not implemented yet (phase 1 skeleton)")
