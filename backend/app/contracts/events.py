"""
Contract: DomainEvent shape and event type catalog.
Connects: core.event_management, monitoring.system_notifications, core.audit_logging
Tests: event type uniqueness; serialization.
"""
from __future__ import annotations
from dataclasses import dataclass

EVENT_TYPES = ["run.submitted", "task.state_changed", "task.result_stored", "tool.installed", "tool.health_changed",
    "entity.created", "entity.merged", "evidence.added", "secret.accessed", "network.request_blocked"]

@dataclass
class DomainEvent:
    type: str
    occurred_at: str
    actor_id: str | None
    payload: dict
