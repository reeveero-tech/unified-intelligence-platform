"""Migrations: upgrade head creates every model table; downgrade base + upgrade again is repeatable."""
import asyncpg

from app.storage.models import Base
from tests.integration.conftest import _plain, alembic, db_url, recreate_db


async def _tables(url):
    c = await asyncpg.connect(_plain(url))
    rows = await c.fetch("select table_name from information_schema.tables where table_schema='public'")
    await c.close()
    return {r[0] for r in rows}


async def test_upgrade_downgrade_upgrade():
    url = db_url("uip_mig")
    await recreate_db("uip_mig")
    expected = set(Base.metadata.tables)
    assert alembic(url, "upgrade", "head").returncode == 0
    assert expected | {"alembic_version"} == await _tables(url)
    r = alembic(url, "downgrade", "base")
    assert r.returncode == 0, r.stderr
    assert not (expected & await _tables(url))
    assert alembic(url, "upgrade", "head").returncode == 0
    assert expected <= await _tables(url)


async def test_constraints_exist(migrated_db):
    c = await asyncpg.connect(_plain(migrated_db))
    names = {r[0] for r in await c.fetch("select conname from pg_constraint")}
    await c.close()
    assert {"ck_task_state", "ck_task_attempts", "ck_member_role"} <= names
