"""
Component: FileStorage  (storage/file_storage)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Content-addressed local file store (sha256 paths) under data/files.

To be developed in this file:
  - Put/get/stream
  - Integrity checks

Inputs:  Bytes
Outputs: FileRef
Connects to: evidence_storage, results
Dependencies: sqlalchemy, asyncpg, redis, local filesystem (pathlib)

Tests required (tests/unit/storage/test_file_storage.py):
  - test_file_storage: put/get/stream
  - test_file_storage: integrity checks
"""
from __future__ import annotations


class FileStorage:
    """Implementation target for storage/file_storage. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("storage/file_storage is not implemented yet (phase 1 skeleton)")
