"""
Contract: entity and relationship types shared by data and intelligence layers.
Tests: type catalog uniqueness.
"""
from __future__ import annotations
from dataclasses import dataclass, field

ENTITY_TYPES = ["person", "username", "email", "phone", "domain", "url", "ip", "organization",
    "location", "image", "account", "device", "document"]

@dataclass
class Entity:
    id: str
    type: str
    value: str
    attributes: dict = field(default_factory=dict)
    confidence: float = 1.0
    provenance_ids: list[str] = field(default_factory=list)

@dataclass
class Relationship:
    id: str
    source_id: str
    target_id: str
    type: str
    confidence: float = 1.0
    provenance_ids: list[str] = field(default_factory=list)
