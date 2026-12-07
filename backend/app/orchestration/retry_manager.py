"""
Component: RetryManager (orchestration/retry_manager)
Status: IMPLEMENTED (phase 1): decides retry from ErrorInfo.retryable + remaining attempts; linear backoff from
manifest retry.backoff_seconds.  Single source of retry policy: manifest retry.retry_on is authoritative for every failure kind, including
worker_lost (lease expiry) decided by the scheduler. Tests: tests/unit/test_retry_policy.py
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone


def should_retry(retryable: bool, attempt: int, max_attempts: int) -> bool:
    return retryable and attempt < max_attempts


def next_attempt_at(backoff_seconds: float, attempt: int) -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=backoff_seconds * attempt)


def retryable_for(retry_policy: dict | None, error_code: str) -> bool:
    return error_code in set((retry_policy or {}).get("retry_on", []))


def decide(retry_policy: dict | None, error_code: str, attempt: int, max_attempts: int) -> bool:
    return should_retry(retryable_for(retry_policy, error_code), attempt, max_attempts)
