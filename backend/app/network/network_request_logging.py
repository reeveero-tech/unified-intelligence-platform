"""
Component: NetworkRequestLogging (network/network_request_logging)
Status: IMPLEMENTED. Sink for EgressProxy decisions -> network_requests table, linked to task/tool/project/user.
Tests: tests/unit/test_egress_proxy.py (sink contract), integration via DB session factory.
"""
from __future__ import annotations

from typing import Any, Callable


def db_sink(session_factory: Callable[[], Any], model: Any):
    async def sink(ev: dict) -> None:
        async with session_factory() as db:
            cols = {c.name for c in model.__table__.columns}
            db.add(model(**{k: v for k, v in ev.items() if k in cols and k != "at"}))
            await db.commit()
    return sink
