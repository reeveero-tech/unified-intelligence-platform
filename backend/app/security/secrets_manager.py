"""
Component: SecretsManager (security/secrets_manager)
Status: IMPLEMENTED (phase 1): store/resolve named secrets encrypted with AES-256-GCM (AAD = secret name).
Values are only decrypted in the worker immediately before execution, injected as env vars, registered with the log
redactor and never persisted in task rows, envelopes or events. Every resolution is audited (`secret.accessed`).
Tests: tests/integration/test_security.py
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import audit_logging
from app.monitoring.application_logging import register_secret
from app.security import encryption_manager as enc
from app.storage.models import Secret


class SecretNotFound(KeyError):
    pass


async def put_secret(session: AsyncSession, key: bytes, name: str, value: str, actor: str) -> None:
    blob = enc.encrypt(key, value.encode(), name.encode())
    stmt = insert(Secret).values(name=name, ciphertext=blob, key_id=enc.key_id(key))
    await session.execute(stmt.on_conflict_do_update(index_elements=["name"], set_={"ciphertext": blob, "key_id": enc.key_id(key)}))
    await audit_logging.append(session, "secret.written", actor=actor, target=f"secret:{name}")


async def resolve(session: AsyncSession, key: bytes, names: list[str], *, actor: str, task_id: str) -> dict[str, str]:
    out = {}
    for name in names:
        row = (await session.execute(select(Secret).where(Secret.name == name))).scalar_one_or_none()
        if row is None:
            raise SecretNotFound(name)
        value = enc.decrypt(key, row.ciphertext, name.encode()).decode()
        register_secret(value)
        out[name] = value
        await audit_logging.append(session, "secret.accessed", actor=actor, target=f"secret:{name}", payload={"task_id": task_id})
    return out
