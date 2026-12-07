"""
Contract: Tool Manifest (validated against manifests/schema/tool-manifest.schema.json).
Status: IMPLEMENTED (phase 1).
Inputs: manifest dict / file.  Outputs: ToolManifest, validation errors (ManifestError).
Connects: tools.tool_registry, tools.tool_execution_manager, security.tool_isolation, security.network_access_policies
Dependencies: jsonschema
Tests: tests/integration/test_contracts.py, tests/structural/test_manifest_schema.py
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import jsonschema

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "manifests" / "schema" / "tool-manifest.schema.json"


class SourceType(str, Enum):
    GIT_REPOSITORY = "git_repository"; PYTHON_PACKAGE = "python_package"; NPM_PACKAGE = "npm_package"
    COMMERCIAL_PLATFORM = "commercial_platform"; EXTERNAL_API = "external_api"; BROWSER_EXTENSION = "browser_extension"
    MOBILE_APPLICATION = "mobile_application"; CURATED_LIST = "curated_list"; UNAVAILABLE = "unavailable_source"; INTERNAL = "internal"


class Interface(str, Enum):
    CLI = "cli"; HTTP_API = "http_api"; PYTHON_PACKAGE = "python_package"; DOCKER = "docker"
    SERVICE = "service"; MCP = "mcp"; BROWSER_EXTENSION = "browser_extension"; EXTERNAL_API = "external_api"


REQUIRED_FIELDS = ["id", "name", "source", "license", "version", "language", "install", "run", "dependencies",
    "system_requirements", "interface", "inputs", "outputs", "network", "api_requirements", "secrets",
    "status", "last_updated"]


class ManifestError(ValueError):
    pass


_schema_cache: dict | None = None


def load_schema() -> dict:
    global _schema_cache
    if _schema_cache is None:
        _schema_cache = json.loads(SCHEMA_PATH.read_text())
    return _schema_cache


def validate_manifest(data: dict) -> None:
    errors = sorted(jsonschema.Draft202012Validator(load_schema()).iter_errors(data), key=lambda e: list(e.path))
    if errors:
        raise ManifestError("; ".join(f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in errors))
    executable = data["status"]["integration"] == "integrated"
    if executable and "adapter" not in data:
        raise ManifestError("integrated tools must declare an adapter section")


def manifest_sha256(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class ToolManifest:
    data: dict
    sha256: str

    @classmethod
    def from_dict(cls, data: dict) -> "ToolManifest":
        validate_manifest(data)
        return cls(data=data, sha256=manifest_sha256(data))

    @property
    def id(self) -> str: return self.data["id"]
    @property
    def version(self) -> str: return self.data["version"].get("installed") or "unversioned"
    @property
    def runtime(self) -> str: return self.data["run"]["runtime"]
    @property
    def isolation(self) -> str: return self.data["run"].get("isolation", "container")
    @property
    def trust(self) -> str: return self.data.get("trust", "untrusted")
    @property
    def adapter(self) -> dict: return self.data.get("adapter", {})
    @property
    def inputs(self) -> list[dict]: return self.data["inputs"]
    @property
    def capabilities(self) -> list[str]: return self.data.get("capabilities", [])
    @property
    def resources(self) -> dict: return self.data.get("resources", {})
    @property
    def retry(self) -> dict: return self.data.get("retry", {"max_attempts": 1, "retry_on": []})
