"""
Contract: ResultEnvelope - the only format tool outputs travel in after adapters (ADR-0010).
Status: IMPLEMENTED (phase 1).
Artifact types: "json", "text", "entity.<ENTITY_TYPE>" (see contracts.entities.ENTITY_TYPES).
Connects: integrations.cli_adapter (producer), data.ingestion and orchestration.result_routing (consumers)
Tests: tests/integration/test_contracts.py, tests/integration/test_e2e.py
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .tasks import ErrorInfo


@dataclass
class Artifact:
    type: str
    value: object | None = None
    file_ref: str | None = None


@dataclass
class ResultEnvelope:
    task_id: str
    tool_id: str
    tool_version: str
    attempt: int
    status: str                      # succeeded | failed | timed_out | cancelled
    artifacts: list[Artifact] = field(default_factory=list)
    error: ErrorInfo | None = None
    raw_result_id: str | None = None
    provenance_id: str | None = None
    network_isolation: str = "unknown"   # netns | none | unknown
    network_destinations_observed: list[str] = field(default_factory=list)
    lifecycle: list[dict] = field(default_factory=list)   # validate/prepare/execute/collect/cleanup with timings

    def to_dict(self) -> dict:
        return asdict(self)
