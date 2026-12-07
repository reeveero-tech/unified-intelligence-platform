"""
Component: BackupSystem  (storage/backup_system)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  pg_dump + file store snapshot + encrypted secrets export.

To be developed in this file:
  - Backup jobs
  - Manifest of backup

Inputs:  Schedule
Outputs: Backup archives
Connects to: security.encryption_manager
Dependencies: sqlalchemy, asyncpg, redis, local filesystem (pathlib)

Tests required (tests/unit/storage/test_backup_system.py):
  - test_backup_system: backup jobs
  - test_backup_system: manifest of backup
"""
from __future__ import annotations


class BackupSystem:
    """Implementation target for storage/backup_system. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("storage/backup_system is not implemented yet (phase 1 skeleton)")
