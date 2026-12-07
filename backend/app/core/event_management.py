"""
Component: EventManagement  (core/event_management)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  In-process event bus + Redis Streams bridge for cross-process events.

To be developed in this file:
  - Publish/subscribe API
  - Redis Streams bridge
  - Event schema versioning

Inputs:  DomainEvent
Outputs: Delivered events
Connects to: all modules, workers
Dependencies: fastapi, sqlalchemy[asyncio], asyncpg, pydantic, app.contracts

Tests required (tests/unit/core/test_event_management.py):
  - test_event_management: publish/subscribe api
  - test_event_management: redis streams bridge
  - test_event_management: event schema versioning
"""
from __future__ import annotations


class EventManagement:
    """Implementation target for core/event_management. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("core/event_management is not implemented yet (phase 1 skeleton)")
