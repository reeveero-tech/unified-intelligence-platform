"""
Contract: DomainEvent shape and event type catalog.
Status: IMPLEMENTED (phase 1) - persisted as task_events rows and published on Redis channel uip:events.
Connects: core.event_management, core.audit_logging, frontend TaskMonitor
Tests: tests/integration/test_contracts.py (catalog uniqueness)
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

EVENT_TYPES = ["task.created", "task.state_changed", "task.cancel_requested", "task.lease_expired",
    "task.result_stored", "run.submitted", "tool.registered", "tool.health_changed",
    "entity.created", "entity.linked", "evidence.added", "secret.accessed", "network.request_blocked"]


@dataclass
class DomainEvent:
    type: str
    occurred_at: str
    actor_id: str | None
    payload: dict

    def __post_init__(self) -> None:
        if self.type not in EVENT_TYPES:
            raise ValueError(f"unknown event type {self.type}")

    def to_dict(self) -> dict:
        return asdict(self)
