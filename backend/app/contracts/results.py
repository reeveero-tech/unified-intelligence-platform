"""
Contract: ResultEnvelope - the only format tool outputs travel in after adapters.
Develop: artifact typing registry; size limits; large artifacts by FileRef.
Connects: integrations.output_mapping, orchestration.result_routing, data.ingestion
Tests: envelope validation, artifact type registry coverage.
"""
from __future__ import annotations
from dataclasses import dataclass, field

@dataclass
class Artifact:
    type: str            # e.g. "entity.email", "file", "json", "text"
    value: object | None = None
    file_ref: str | None = None   # sha256 path in storage.file_storage

@dataclass
class ResultEnvelope:
    task_id: str
    tool_id: str
    tool_version: str
    status: str          # succeeded | failed
    artifacts: list[Artifact] = field(default_factory=list)
    raw_result_ref: str | None = None
    error: dict | None = None
    network_destinations_observed: list[str] = field(default_factory=list)
