"""
Alembic environment: runs migrations with a sync psycopg-free path using the asyncpg URL through
SQLAlchemy's async engine. URL read from UIP_DATABASE_URL (validated by config_manager).
Tests: tests/integration/test_migrations.py (upgrade head, downgrade base, upgrade again).
"""
import asyncio
import os
import sys
from pathlib import Path

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.storage.models import Base  # noqa: E402

target_metadata = Base.metadata


def _do(conn):
    context.configure(connection=conn, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def _run():
    engine = create_async_engine(os.environ["UIP_DATABASE_URL"])
    async with engine.connect() as conn:
        await conn.run_sync(_do)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(url=os.environ["UIP_DATABASE_URL"], target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(_run())
