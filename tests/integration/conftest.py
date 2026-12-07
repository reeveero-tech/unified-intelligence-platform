"""
Integration fixtures - REAL services, isolated test database.
  UIP_TEST_PG_ADMIN_URL  e.g. postgresql+asyncpg://postgres:<pw>@127.0.0.1:5432/postgres (used to create uip_it)
  UIP_TEST_REDIS_URL     e.g. redis://127.0.0.1:6379/15 (flushed before each test)
The test DB is dropped/recreated once per session and migrated with `alembic upgrade head` (subprocess).
"""
from __future__ import annotations

import asyncio
import base64
import os
import subprocess
import sys
import uuid
from pathlib import Path

import asyncpg
import httpx
import pytest
import redis as redis_sync

from app.core.authentication import hash_password
from app.core.config_manager import load_settings

ROOT = Path(__file__).resolve().parents[2]
ADMIN_URL = os.environ.get("UIP_TEST_PG_ADMIN_URL")
REDIS_URL = os.environ.get("UIP_TEST_REDIS_URL")
TEST_DB = "uip_it"
PASSWORD = "correct-horse-battery-staple"

if not ADMIN_URL or not REDIS_URL:
    pytest.skip("UIP_TEST_PG_ADMIN_URL and UIP_TEST_REDIS_URL are required for integration tests", allow_module_level=True)


def db_url(name: str) -> str:
    return ADMIN_URL.rsplit("/", 1)[0] + "/" + name


def _plain(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://")


async def recreate_db(name: str) -> None:
    c = await asyncpg.connect(_plain(ADMIN_URL))
    await c.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    await c.execute(f'CREATE DATABASE "{name}"')
    await c.close()


def alembic(url: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "alembic", "-c", str(ROOT / "backend" / "alembic.ini"), *args],
                          env={**os.environ, "UIP_DATABASE_URL": url}, capture_output=True, text=True, cwd=ROOT / "backend")


MASTER_KEY = base64.urlsafe_b64encode(os.urandom(32)).decode()


@pytest.fixture(scope="session")
def migrated_db():
    asyncio.run(recreate_db(TEST_DB))
    r = alembic(db_url(TEST_DB), "upgrade", "head")
    assert r.returncode == 0, r.stderr
    return db_url(TEST_DB)


@pytest.fixture
def settings(migrated_db, tmp_path):
    redis_sync.Redis.from_url(REDIS_URL).flushdb()
    return load_settings(env="test", database_url=migrated_db, redis_url=REDIS_URL, master_key=MASTER_KEY,
                         data_dir=tmp_path, lease_seconds=2, pending_requeue_seconds=1)


def worker_env(settings) -> dict:
    return {**os.environ, "UIP_ENV": "test", "UIP_DATABASE_URL": settings.sqlalchemy_url, "UIP_REDIS_URL": REDIS_URL,
            "UIP_MASTER_KEY": MASTER_KEY, "UIP_DATA_DIR": str(settings.data_dir), "UIP_LEASE_SECONDS": "2",
            "PYTHONPATH": f"{ROOT / 'backend'}:{ROOT}"}


@pytest.fixture
async def app(settings):
    from app.core.application import create_app
    application = create_app(settings)
    async with application.router.lifespan_context(application):
        yield application


@pytest.fixture
async def client(app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def make_user(app, *, admin: bool = False) -> str:
    from app.storage.models import User
    email = f"u{uuid.uuid4().hex[:10]}@example.com"
    async with app.state.sessionmaker() as s:
        s.add(User(email=email, password_hash=hash_password(PASSWORD), is_admin=admin, is_active=True))
        await s.commit()
    return email


async def login(client, email: str) -> dict:
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture
async def analyst(app, client):
    email = await make_user(app)
    h = await login(client, email)
    pid = (await client.post("/api/v1/projects", json={"name": "it"}, headers=h)).json()["id"]
    return {"email": email, "headers": h, "project_id": pid}


@pytest.fixture
async def worker(settings):
    from workers.common import make_context
    ctx = make_context("test-worker", settings)
    await ctx.queue.ensure_group()
    yield ctx
    await ctx.close()


async def submit(client, analyst, **inputs) -> dict:
    timeout = inputs.pop("_timeout", None)
    body = {"project_id": analyst["project_id"], "tool_id": "uip.demo.echo", "inputs": inputs}
    if timeout:
        body["timeout_seconds"] = timeout
    r = await client.post("/api/v1/tasks", json=body, headers=analyst["headers"])
    assert r.status_code == 201, r.text
    return r.json()


async def detail(client, analyst, tid: str) -> dict:
    r = await client.get(f"/api/v1/tasks/{tid}", headers=analyst["headers"])
    assert r.status_code == 200, r.text
    return r.json()
