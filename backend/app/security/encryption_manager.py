"""
Component: EncryptionManager  (security/encryption_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Envelope encryption (AES-256-GCM data keys wrapped by master key).

To be developed in this file:
  - Encrypt/decrypt
  - Key rotation

Inputs:  Plaintext
Outputs: Ciphertext
Connects to: key_management
Dependencies: cryptography (AES-GCM / Fernet), argon2-cffi, app.storage.database

Tests required (tests/unit/security/test_encryption_manager.py):
  - test_encryption_manager: encrypt/decrypt
  - test_encryption_manager: key rotation
"""
from __future__ import annotations


class EncryptionManager:
    """Implementation target for security/encryption_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("security/encryption_manager is not implemented yet (phase 1 skeleton)")
