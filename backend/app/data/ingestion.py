"""
Component: DataIngestion (data/ingestion)
Status: IMPLEMENTED (phase 1) for tool results:
  raw output -> raw_results; provenance row (tool, version, manifest hash, inputs hash, attempt);
  entity.* artifacts -> entities upsert (unique type+value) + entity_provenance link + entity_revisions on create.
Normalization/validation/resolution pipeline beyond exact match is phase 5.
Tests: tests/integration/test_e2e.py::test_provenance_and_entities
"""
from __future__ import annotations

import hashlib
import json

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts.adapter import ProcessOutcome
from app.contracts.manifest import ToolManifest
from app.contracts.results import ResultEnvelope
from app.storage.models import Entity, EntityProvenance, EntityRevision, Provenance, RawResult, TaskRun


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


async def store_result(session: AsyncSession, task: TaskRun, manifest: ToolManifest, outcome: ProcessOutcome,
                       envelope: ResultEnvelope) -> list[str]:
    raw = RawResult(task_id=task.id, attempt=task.attempt, exit_code=outcome.exit_code, stdout=outcome.stdout,
                    stderr=outcome.stderr, stdout_sha256=_sha(outcome.stdout), truncated=outcome.truncated,
                    duration_ms=outcome.duration_ms, network_isolation=outcome.network_isolation)
    session.add(raw)
    await session.flush()
    prov = Provenance(task_id=task.id, raw_result_id=raw.id, tool_id=task.tool_id, tool_version=task.tool_version,
                      manifest_sha256=manifest.sha256, attempt=task.attempt,
                      inputs_sha256=_sha(json.dumps(task.inputs, sort_keys=True)))
    session.add(prov)
    await session.flush()
    envelope.raw_result_id, envelope.provenance_id = str(raw.id), str(prov.id)
    entity_ids = []
    if envelope.status != "succeeded":
        return entity_ids
    for art in envelope.artifacts:
        if not art.type.startswith("entity."):
            continue
        etype = art.type.split(".", 1)[1]
        res = await session.execute(insert(Entity).values(type=etype, value=str(art.value))
                                    .on_conflict_do_nothing().returning(Entity.id))
        new_id = res.scalar()
        if new_id is not None:
            session.add(EntityRevision(entity_id=new_id, revision=1, provenance_id=prov.id,
                                       data={"type": etype, "value": str(art.value)}))
            eid = new_id
        else:
            eid = (await session.execute(select(Entity.id).where(Entity.type == etype, Entity.value == str(art.value)))).scalar_one()
        await session.execute(insert(EntityProvenance).values(entity_id=eid, provenance_id=prov.id).on_conflict_do_nothing())
        entity_ids.append(str(eid))
    return entity_ids
