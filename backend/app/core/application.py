"""
Component: Application  (core/application)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Assembles the FastAPI app: lifespan, router mounting, dependency container wiring.

To be developed in this file:
  - Lifespan startup/shutdown
  - Router registration from all modules
  - DI container

Inputs:  Settings
Outputs: ASGI application
Connects to: api_gateway, config_manager, storage.database
Dependencies: fastapi, sqlalchemy[asyncio], asyncpg, pydantic, app.contracts

Tests required (tests/unit/core/test_application.py):
  - test_application: lifespan startup/shutdown
  - test_application: router registration from all modules
  - test_application: di container
"""
from __future__ import annotations


class Application:
    """Implementation target for core/application. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("core/application is not implemented yet (phase 1 skeleton)")
