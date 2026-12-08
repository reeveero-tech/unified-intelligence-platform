"""
Component: ServiceHealth (monitoring/service_health)
Status: IMPLEMENTED (phase 1).
Contract:
  /health = the API process is alive.
  /ready  = CONTROL-PLANE readiness: PostgreSQL reachable, schema at the Alembic head, Redis reachable,
            and the task consumer group present. It reports the worker heartbeats it can see
            (`uip:workers:*`, TTL 15s) but does NOT gate on them by default, because /ready must answer
            before workers have started. Set `UIP_READY_REQUIRE_WORKERS=true` to make a missing heartbeat
            (and a missing consumer group) fail readiness — docker compose does exactly that, so the
            compose smoke check proves workers are alive, not just that the API answers.
  It does not claim that any tool, adapter or integration is runnable.
Tests: tests/integration/test_api.py::test_health_ready, ::test_ready_can_require_workers
"""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.storage.database import migration_status

router = APIRouter()


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/ready")
async def ready(request: Request):
    st = request.app.state
    settings = st.settings
    checks: dict = {}
    try:
        async with st.engine.connect() as c:
            await c.execute(text("select 1"))
        cur, head = await migration_status(st.engine)
        checks["database"] = "ok"
        checks["migrations"] = "ok" if cur == head else f"at {cur}, head {head}"
    except Exception as e:  # noqa: BLE001
        checks["database"] = f"error: {type(e).__name__}"
    workers: list[str] = []
    group = "unknown"
    try:
        await st.redis.ping()
        checks["redis"] = "ok"
        workers = sorted([k.split(":", 2)[2] async for k in st.redis.scan_iter("uip:workers:*")])
        try:
            groups = await st.redis.xinfo_groups(settings.stream_name)
            names = [g.get("name") for g in groups]
            group = "ok" if settings.consumer_group in names else "missing"
        except Exception as e:  # noqa: BLE001
            group = f"error: {type(e).__name__}"
    except Exception as e:  # noqa: BLE001
        checks["redis"] = f"error: {type(e).__name__}"
    checks["consumer_group"] = group
    checks["workers"] = {
        "alive": workers,
        "status": "ok" if workers else "missing",
        "required": bool(settings.ready_require_workers),
    }
    ok = checks.get("database") == "ok" and checks.get("migrations") == "ok" and checks.get("redis") == "ok"
    if settings.ready_require_workers:
        ok = ok and bool(workers) and group == "ok"
    return JSONResponse({"ready": ok, "scope": "control_plane", "checks": checks},
                        status_code=200 if ok else 503)
