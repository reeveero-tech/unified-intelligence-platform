"""
Component: SecretsManager  (security/secrets_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Secret references and resolution; secrets never stored in plaintext or in repo.

To be developed in this file:
  - Secret CRUD
  - Reference resolution at execution time

Inputs:  Secret commands
Outputs: Secret values (in memory only)
Connects to: encryption_manager
Dependencies: cryptography (AES-GCM / Fernet), argon2-cffi, app.storage.database

Tests required (tests/unit/security/test_secrets_manager.py):
  - test_secrets_manager: secret crud
  - test_secrets_manager: reference resolution at execution time
"""
from __future__ import annotations


class SecretsManager:
    """Implementation target for security/secrets_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("security/secrets_manager is not implemented yet (phase 1 skeleton)")
