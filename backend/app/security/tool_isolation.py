"""
Component: ToolIsolation (security/tool_isolation)
Status: IMPLEMENTED (phase 3) - enforced by the runtime, not merely documented.

Rules (ADR-0015, amended in phase 3):
  - Every tool whose trust is `external` or `untrusted` MUST run in the isolated sandbox driver
    (runtime.sandbox_runtime). Isolation `container`/`process`/`venv` for untrusted code is refused, because a
    bare process on the host is not a boundary.
  - `builtin` tools may run in-process (they ship in this repository and are reviewed here).
  - The requested isolation and the trust label must agree, so a manifest cannot silently downgrade itself:
    declaring isolation=none while trust=untrusted is a refusal, not a warning.
  - If the host cannot provide the sandbox (no user namespaces), untrusted execution is refused
    (isolation_unavailable) rather than degraded.
Tests: tests/integration/test_runtime.py, tests/integration/test_sandbox_runtime.py
"""
from __future__ import annotations

from app.contracts.manifest import ToolManifest
from app.runtime.sandbox_runtime import sandbox_available

TRUSTED = {"builtin"}


class IsolationRefused(RuntimeError):
    code = "isolation_unavailable"


def is_trusted(manifest: ToolManifest) -> bool:
    return manifest.trust in TRUSTED


def driver_key(manifest: ToolManifest) -> str:
    """The runtime driver a manifest must be executed with. Trusted builtins keep their own runtime; everything
    else is forced through the sandbox regardless of what the manifest asks for."""
    return manifest.runtime if is_trusted(manifest) else "sandbox"


def check(manifest: ToolManifest) -> str:
    if is_trusted(manifest):
        return manifest.isolation
    if manifest.isolation == "none":
        raise IsolationRefused(f"{manifest.id}: isolation=none is not allowed for trust={manifest.trust}")
    if not sandbox_available():
        raise IsolationRefused(f"{manifest.id}: trust={manifest.trust} requires the isolated sandbox, "
                               f"which is unavailable on this host")
    return "sandbox"
