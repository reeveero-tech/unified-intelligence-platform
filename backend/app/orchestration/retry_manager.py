"""
Component: RetryManager (orchestration/retry_manager)
Status: IMPLEMENTED (phase 1): decides retry from ErrorInfo.retryable + remaining attempts; linear backoff from
manifest retry.backoff_seconds.  Tests: tests/integration/test_e2e.py::test_failure_retries_then_fails
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone


def should_retry(retryable: bool, attempt: int, max_attempts: int) -> bool:
    return retryable and attempt < max_attempts


def next_attempt_at(backoff_seconds: float, attempt: int) -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=backoff_seconds * attempt)
