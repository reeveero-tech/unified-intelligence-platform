"""
Component: Application (core/application)
Status: IMPLEMENTED (phase 1): create_app(settings) with lifespan - logging + secret redaction registration,
DB engine/sessionmaker, Redis client + consumer group (startup tolerates Redis being down; /ready reports it),
tool registry sync from manifests/tools, CORS limited to configured origins; disposes resources on shutdown.
Tests: tests/integration/test_api.py
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.api_gateway import router as api_router
from app.core.config_manager import Settings, get_settings
from app.monitoring import service_health
from app.monitoring.application_logging import configure_logging, register_secret
from app.orchestration.task_queue_manager import TaskQueue, make_redis
from app.storage.database import make_engine, make_sessionmaker
from app.tools.tool_registry import sync_manifests

log = logging.getLogger("uip.app")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging()
        for s in (settings.master_key, settings.database_url, settings.redis_url):
            register_secret(s.get_secret_value())
        app.state.settings = settings
        app.state.engine = make_engine(settings.sqlalchemy_url)
        app.state.sessionmaker = make_sessionmaker(app.state.engine)
        app.state.redis = make_redis(settings.redis_url.get_secret_value())
        app.state.queue = TaskQueue(app.state.redis, settings.stream_name, settings.consumer_group)
        app.state.background = set()   # workflow runs driven by this API process
        try:
            await app.state.queue.ensure_group()
        except Exception as e:  # noqa: BLE001
            log.warning("redis unavailable at startup: %s", type(e).__name__)
        async with app.state.sessionmaker() as s:
            result = await sync_manifests(s, settings.manifests_dir)
            await s.commit()
        log.info("tools registered: %s invalid: %s", result["registered"], list(result["invalid"]))
        from app.orchestration.workflow_service import resume_interrupted
        resumed = await resume_interrupted(app.state)
        if resumed:
            log.info("resumed %d interrupted workflow run(s)", len(resumed))
        yield
        await app.state.redis.aclose()
        await app.state.engine.dispose()

    app = FastAPI(title="Unified Intelligence Platform", version="0.1.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST"],
                       allow_headers=["authorization", "content-type"])
    app.include_router(service_health.router)
    app.include_router(api_router)
    return app
