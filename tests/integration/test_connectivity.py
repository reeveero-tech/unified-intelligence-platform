"""Real PostgreSQL and Redis connectivity, queue round trip, Redis reconnect after the server kills the client."""
import redis as redis_sync
from sqlalchemy import text

from app.orchestration.task_queue_manager import TaskQueue, make_redis
from app.storage.database import make_engine, migration_status


async def test_postgres_and_migration_head(settings):
    eng = make_engine(settings.sqlalchemy_url)
    async with eng.connect() as c:
        assert (await c.execute(text("select 1"))).scalar() == 1
    cur, head = await migration_status(eng)
    assert cur == head
    await eng.dispose()


async def test_queue_roundtrip(settings):
    r = make_redis(settings.redis_url.get_secret_value())
    q = TaskQueue(r, "uip:test", "g")
    await q.ensure_group()
    await q.ensure_group()  # idempotent
    await q.enqueue("abc", 1)
    [(mid, f)] = await q.read("c1", block_ms=500)
    assert f == {"task_id": "abc", "attempt": "1"}
    await q.ack(mid)
    assert await q.read("c1", block_ms=100) == []
    await r.aclose()


async def test_reconnect_after_connection_killed(settings):
    url = settings.redis_url.get_secret_value()
    r = make_redis(url)
    assert await r.ping()
    killed = redis_sync.Redis.from_url(url).client_kill_filter(_type="normal", skipme=True)
    assert killed >= 1
    assert await r.ping()  # transparently reconnected
    await r.aclose()
