"""
Contract: Tool Manifest model (mirrors manifests/schema/tool-manifest.schema.json).
Develop: pydantic model generation from the JSON schema; validation helper.
Inputs: tool.manifest.json  Outputs: ToolManifest
Connects: tools.tool_registry, tools.tool_installation_manager, security.network_access_policies
Dependencies: stdlib only (dataclasses) for now; pydantic in phase 2.
Tests: tests/structural/test_manifest_schema.py (schema validity, required fields parity).
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum

class SourceType(str, Enum):
    GIT_REPOSITORY = "git_repository"; PYTHON_PACKAGE = "python_package"; NPM_PACKAGE = "npm_package"
    COMMERCIAL_PLATFORM = "commercial_platform"; EXTERNAL_API = "external_api"; BROWSER_EXTENSION = "browser_extension"
    MOBILE_APPLICATION = "mobile_application"; CURATED_LIST = "curated_list"; UNAVAILABLE = "unavailable_source"

class Interface(str, Enum):
    CLI = "cli"; HTTP_API = "http_api"; PYTHON_PACKAGE = "python_package"; DOCKER = "docker"
    SERVICE = "service"; MCP = "mcp"; BROWSER_EXTENSION = "browser_extension"; EXTERNAL_API = "external_api"

REQUIRED_FIELDS = ["id", "name", "source", "license", "version", "language", "install", "run", "dependencies",
    "system_requirements", "interface", "inputs", "outputs", "network", "api_requirements", "secrets",
    "status", "last_updated"]

@dataclass
class ToolManifest:
    id: str
    name: str
    source: dict
    license: dict
    version: dict
    language: list[str]
    install: dict
    run: dict
    interface: Interface
    dependencies: dict = field(default_factory=dict)
    system_requirements: dict = field(default_factory=dict)
    inputs: list[dict] = field(default_factory=list)
    outputs: list[dict] = field(default_factory=list)
    network: dict = field(default_factory=dict)
    api_requirements: list[dict] = field(default_factory=list)
    secrets: list[dict] = field(default_factory=list)
    status: dict = field(default_factory=dict)
    last_updated: str = ""
