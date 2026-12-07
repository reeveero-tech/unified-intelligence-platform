"""
Component: EncryptionManager (security/encryption_manager)
Status: IMPLEMENTED (phase 1): AES-256-GCM with the master key (32 bytes, UIP_MASTER_KEY). Ciphertext layout:
nonce(12) || ciphertext+tag. key_id = first 16 hex of sha256(key) so rotation can tell keys apart.
Envelope (per-secret data keys) and rotation re-wrap are phase 6 (documented in the phase report).
Tests: tests/integration/test_security.py
"""
from __future__ import annotations

import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def key_id(key: bytes) -> str:
    return hashlib.sha256(key).hexdigest()[:16]


def encrypt(key: bytes, plaintext: bytes, aad: bytes) -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(key).encrypt(nonce, plaintext, aad)


def decrypt(key: bytes, blob: bytes, aad: bytes) -> bytes:
    return AESGCM(key).decrypt(blob[:12], blob[12:], aad)
