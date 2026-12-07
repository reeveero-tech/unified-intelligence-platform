"""
Component: ToolIsolation (security/tool_isolation)
Status: IMPLEMENTED (phase 1) - enforced, not just documented.
Rules (ADR-0015):
  - isolation=container: requires the isolated runner (phase 3). Refused now with isolation_unavailable;
    the worker never gets the Docker socket.
  - isolation=process|venv|none: allowed ONLY for trust in {builtin, verified}. Untrusted tools are refused.
  - Docker/process isolation alone is not considered sufficient for untrusted code (ADR-0015).
Tests: tests/integration/test_runtime.py
"""
from __future__ import annotations

from app.contracts.manifest import ToolManifest


class IsolationRefused(RuntimeError):
    code = "isolation_unavailable"


def check(manifest: ToolManifest) -> str:
    iso = manifest.isolation
    if iso == "container":
        raise IsolationRefused(f"{manifest.id}: container isolation runner is not available in this phase")
    if manifest.trust not in ("builtin", "verified"):
        raise IsolationRefused(f"{manifest.id}: trust={manifest.trust} requires container isolation")
    return iso
