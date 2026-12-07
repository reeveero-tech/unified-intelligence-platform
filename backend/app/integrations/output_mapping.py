"""
Component: OutputMapping (integrations/output_mapping)
Status: IMPLEMENTED (phase 1): parses stdout (json_stdout | text_stdout) and maps declared paths to Artifacts.
Artifact type "entities" expands a list of {type, value} into `entity.<type>` artifacts (types validated against
contracts.entities.ENTITY_TYPES; unknown types are rejected, not silently stored).
Tests: tests/integration/test_contracts.py
"""
from __future__ import annotations

import json

from app.contracts.entities import ENTITY_TYPES
from app.contracts.results import Artifact


class OutputError(ValueError):
    pass


def map_output(output_spec: dict, stdout: str) -> list[Artifact]:
    if output_spec["parser"] == "text_stdout":
        return [Artifact(type="text", value=stdout)]
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as e:
        raise OutputError(f"stdout is not valid JSON: {e.msg}") from e
    arts = [Artifact(type="json", value=data)]
    for m in output_spec.get("artifacts", []):
        val = data.get(m["path"]) if isinstance(data, dict) else None
        if val is None:
            continue
        if m["type"] == "entities":
            for ent in val:
                if ent.get("type") not in ENTITY_TYPES:
                    raise OutputError(f"unknown entity type {ent.get('type')!r}")
                arts.append(Artifact(type=f"entity.{ent['type']}", value=str(ent["value"])))
        else:
            arts.append(Artifact(type=m["type"], value=val))
    return arts
