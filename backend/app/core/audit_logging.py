"""
Component: AuditLogging (core/audit_logging)
Status: IMPLEMENTED (phase 1).
Append-only, hash-chained audit trail. hash = sha256(prev_hash | canonical JSON of entry). Appends are serialized
with a transaction-scoped advisory lock so the chain has no forks. verify_chain() recomputes every link.
Tests: tests/integration/test_e2e.py (chain verifies after a run; tampering detected)
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.storage.models import AuditLog

GENESIS = "0" * 64
AUDIT_LOCK_KEY = 7_301_001


def _digest(prev: str, actor: str | None, action: str, target: str | None, payload: dict, at: datetime) -> str:
    body = json.dumps({"actor": actor, "action": action, "target": target, "payload": payload,
                       "at": at.isoformat()}, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(f"{prev}|{body}".encode()).hexdigest()


async def append(session: AsyncSession, action: str, *, actor: str | None, target: str | None = None,
                 payload: dict | None = None) -> AuditLog:
    payload = payload or {}
    await session.execute(text("select pg_advisory_xact_lock(:k)"), {"k": AUDIT_LOCK_KEY})
    prev = (await session.execute(select(AuditLog.hash).order_by(AuditLog.id.desc()).limit(1))).scalar() or GENESIS
    at = datetime.now(timezone.utc)
    row = AuditLog(actor_id=actor, action=action, target=target, payload=payload, prev_hash=prev,
                   hash=_digest(prev, actor, action, target, payload, at), at=at)
    session.add(row)
    await session.flush()
    return row


async def verify_chain(session: AsyncSession) -> tuple[bool, int | None]:
    """Returns (ok, first_bad_id)."""
    prev = GENESIS
    for row in (await session.execute(select(AuditLog).order_by(AuditLog.id))).scalars():
        if row.prev_hash != prev or row.hash != _digest(prev, row.actor_id, row.action, row.target, row.payload, row.at):
            return False, row.id
        prev = row.hash
    return True, None
