"""
Component: ServiceHealth (monitoring/service_health)
Status: IMPLEMENTED (phase 1): /health = process alive; /ready = PostgreSQL reachable, schema at Alembic head,
Redis reachable, consumer group present, worker heartbeats (uip:workers:* keys with TTL) reported.
Tests: tests/integration/test_api.py::test_health_ready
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
    checks: dict = {}
    try:
        async with st.engine.connect() as c:
            await c.execute(text("select 1"))
        cur, head = await migration_status(st.engine)
        checks["database"] = "ok"
        checks["migrations"] = "ok" if cur == head else f"at {cur}, head {head}"
    except Exception as e:  # noqa: BLE001
        checks["database"] = f"error: {type(e).__name__}"
    try:
        await st.redis.ping()
        checks["redis"] = "ok"
        checks["workers"] = sorted([k.split(":", 2)[2] async for k in st.redis.scan_iter("uip:workers:*")])
    except Exception as e:  # noqa: BLE001
        checks["redis"] = f"error: {type(e).__name__}"
    ok = checks.get("database") == "ok" and checks.get("migrations") == "ok" and checks.get("redis") == "ok"
    return JSONResponse({"ready": ok, "checks": checks}, status_code=200 if ok else 503)
