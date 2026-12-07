"""
Component: ToolRegistry (tools/tool_registry)
Status: IMPLEMENTED (phase 1).
sync_manifests(): loads every manifests/tools/*.json, validates it (schema + adapter rule), upserts `tools` and
appends to `tool_versions` when (version, manifest hash) is new; invalid manifests are reported, never registered.
get_tool(): returns the registered ToolManifest (DB is authoritative at execution time).
Adding a tool = adding a manifest file; no core change (audit F-20).
Tests: tests/integration/test_e2e.py, tests/integration/test_contracts.py
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts.manifest import ManifestError, ToolManifest
from app.core import audit_logging
from app.storage.models import Tool, ToolVersion

log = logging.getLogger("uip.registry")


class ToolNotFound(LookupError):
    pass


def load_manifest_files(directory: Path) -> tuple[list[ToolManifest], dict[str, str]]:
    ok, bad = [], {}
    for p in sorted(directory.glob("*.json")):
        try:
            ok.append(ToolManifest.from_dict(json.loads(p.read_text())))
        except (ManifestError, json.JSONDecodeError) as e:
            bad[p.name] = str(e)
    return ok, bad


async def sync_manifests(session: AsyncSession, directory: Path) -> dict:
    manifests, bad = load_manifest_files(directory)
    for name, err in bad.items():
        log.error("invalid manifest %s: %s", name, err)
    for m in manifests:
        stmt = insert(Tool).values(id=m.id, name=m.data["name"], manifest=m.data, manifest_sha256=m.sha256,
                                   current_version=m.version, lifecycle_state="registered")
        await session.execute(stmt.on_conflict_do_update(index_elements=["id"], set_={
            "name": m.data["name"], "manifest": m.data, "manifest_sha256": m.sha256,
            "current_version": m.version, "updated_at": func.now()}))
        res = await session.execute(insert(ToolVersion).values(tool_id=m.id, version=m.version, manifest_sha256=m.sha256,
                                                               manifest=m.data).on_conflict_do_nothing())
        if res.rowcount:
            await audit_logging.append(session, "tool.registered", actor="system", target=f"tool:{m.id}",
                                       payload={"version": m.version, "manifest_sha256": m.sha256})
    return {"registered": [m.id for m in manifests], "invalid": bad}


async def get_tool(session: AsyncSession, tool_id: str) -> ToolManifest:
    row = (await session.execute(select(Tool).where(Tool.id == tool_id, Tool.enabled.is_(True)))).scalar_one_or_none()
    if row is None:
        raise ToolNotFound(tool_id)
    return ToolManifest(data=row.manifest, sha256=row.manifest_sha256)


async def list_tools(session: AsyncSession) -> list[Tool]:
    return list((await session.execute(select(Tool).order_by(Tool.id))).scalars())
