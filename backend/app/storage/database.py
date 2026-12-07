"""
Component: Database (storage/database)
Status: IMPLEMENTED (phase 1).
Async SQLAlchemy engine + session factory (asyncpg). Schema is owned by Alembic (backend/alembic);
`migration_status()` compares the DB revision with the script head for the readiness check.
Tests: tests/integration/test_connectivity.py, tests/integration/test_migrations.py
"""
from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def make_engine(url: str) -> AsyncEngine:
    return create_async_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5)


def make_sessionmaker(engine: AsyncEngine) -> async_sessionmaker:
    return async_sessionmaker(engine, expire_on_commit=False)


def alembic_head() -> str:
    cfg = Config(str(ALEMBIC_INI))
    return ScriptDirectory.from_config(cfg).get_current_head()


async def migration_status(engine: AsyncEngine) -> tuple[str | None, str]:
    async with engine.connect() as c:
        try:
            current = (await c.execute(text("select version_num from alembic_version"))).scalar()
        except Exception:  # noqa: BLE001 - table missing => not migrated
            current = None
    return current, alembic_head()
