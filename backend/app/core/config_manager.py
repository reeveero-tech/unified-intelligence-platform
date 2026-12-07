"""
Component: ConfigManager  (core/config_manager)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Layered configuration: defaults < config/*.yaml < env vars; typed settings.

To be developed in this file:
  - Settings model
  - YAML loader
  - Env override
  - Runtime reload for safe keys

Inputs:  config/*.yaml, env
Outputs: Settings
Connects to: all modules
Dependencies: fastapi, sqlalchemy[asyncio], asyncpg, pydantic, app.contracts

Tests required (tests/unit/core/test_config_manager.py):
  - test_config_manager: settings model
  - test_config_manager: yaml loader
  - test_config_manager: env override
  - test_config_manager: runtime reload for safe keys
"""
from __future__ import annotations


class ConfigManager:
    """Implementation target for core/config_manager. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("core/config_manager is not implemented yet (phase 1 skeleton)")
