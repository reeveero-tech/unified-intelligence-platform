"""
Component: ConfigManager (core/config_manager)
Status: IMPLEMENTED (phase 1).
Layered settings: config/default.yaml (optional, UIP_CONFIG_FILE) < environment variables UIP_*.
Fails fast at startup: missing DATABASE_URL/REDIS_URL, placeholder passwords, or a master key that is not
32 bytes urlsafe-base64 are rejected. Secret values are SecretStr and never rendered in logs/repr.
Inputs: env, YAML.  Outputs: Settings.
Connects: every module.  Dependencies: pydantic-settings, pyyaml.
Tests: tests/integration/test_security.py (rejects bad keys/placeholders)
"""
from __future__ import annotations

import base64
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
PLACEHOLDERS = ("change-me", "changeme", "password", "generate-with", "example")


def _yaml_defaults() -> dict:
    path = Path(os.environ.get("UIP_CONFIG_FILE", REPO_ROOT / "config" / "default.yaml"))
    if not path.exists():
        return {}
    raw = yaml.safe_load(path.read_text()) or {}
    out = {}
    if (n := raw.get("network")) and "mode" in n:
        out["network_mode"] = n["mode"]
    if o := raw.get("orchestration"):
        out.update({k: o[k] for k in ("default_timeout_seconds", "max_parallel_tasks") if k in o})
    return out


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="UIP_", extra="ignore")

    env: Literal["development", "test", "production"] = "development"
    database_url: SecretStr
    redis_url: SecretStr
    master_key: SecretStr
    manifests_dir: Path = REPO_ROOT / "manifests" / "tools"
    data_dir: Path = REPO_ROOT / "data"
    runtime_dir: Path = REPO_ROOT / "runtime"          # mirrors, per-tool venvs, build evidence (outside the repo)
    artifact_dir: Path | None = None                   # content-addressed artifact store (default: data_dir/artifacts)
    max_queued_per_project: int = 25                   # backpressure: queue admission per project
    max_running_global: int = 8
    artifact_retention_days: int = 90                        # backpressure: tasks running at once across workers
    network_mode: Literal["offline", "online", "local_first"] = "local_first"
    default_timeout_seconds: int = 600
    max_parallel_tasks: int = 4
    session_ttl_hours: int = 12
    stream_name: str = "uip:tasks"
    consumer_group: str = "tool-workers"
    lease_seconds: int = 30
    scheduler_interval_seconds: float = 1.0
    ready_require_workers: bool = False
    pending_requeue_seconds: int = 10
    cors_origins: list[str] = ["http://127.0.0.1:5173", "http://localhost:5173"]

    @field_validator("database_url", "redis_url")
    @classmethod
    def _no_placeholder(cls, v: SecretStr) -> SecretStr:
        s = v.get_secret_value()
        if not s or any(p in s.lower() for p in PLACEHOLDERS):
            raise ValueError("connection URL is empty or contains a placeholder password")
        return v

    @field_validator("master_key")
    @classmethod
    def _key(cls, v: SecretStr) -> SecretStr:
        try:
            raw = base64.urlsafe_b64decode(v.get_secret_value().encode())
        except Exception as e:  # noqa: BLE001
            raise ValueError("UIP_MASTER_KEY must be urlsafe base64") from e
        if len(raw) != 32:
            raise ValueError("UIP_MASTER_KEY must decode to exactly 32 bytes (AES-256)")
        return v

    @property
    def effective_artifact_dir(self) -> Path:
        return self.artifact_dir or (self.data_dir / "artifacts")

    @property
    def master_key_bytes(self) -> bytes:
        return base64.urlsafe_b64decode(self.master_key.get_secret_value().encode())

    @property
    def sqlalchemy_url(self) -> str:
        return self.database_url.get_secret_value()


def load_settings(**overrides) -> Settings:
    return Settings(**{**_yaml_defaults(), **overrides})


@lru_cache
def get_settings() -> Settings:
    return load_settings()
