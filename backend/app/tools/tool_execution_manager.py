"""
Component: ToolExecutionManager (tools/tool_execution_manager)
Status: IMPLEMENTED (phase 1; isolation enforced by the phase-3 sandbox driver).

TaskEnvelope + ToolManifest -> (ProcessOutcome | None, ResultEnvelope):
  isolation check -> network policy -> adapter.build_args -> runtime driver.execute -> adapter.parse_output.
Policy refusals become failed ResultEnvelopes (not exceptions) so the state machine records them.

Two execution paths, decided by security.tool_isolation:
  * trusted  (trust=builtin): the tool's own runtime driver (python/cli) runs it in-process.
  * untrusted (everything else): the sandbox driver is forced. Only the tool's code directory and its per-tool
    virtualenv are mounted read-only into the sandbox; the work directory is the only writable path.
Secrets are passed as env and injected inside the sandbox from a 0600 file, never on the command line.
Tests: tests/integration/test_runtime.py, tests/integration/test_e2e.py, tests/integration/test_sandbox_runtime.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from app.runtime.python_runtime import RuntimeEnvironmentMissing

from app.contracts.adapter import ProcessOutcome, ResourceLimits, RuntimeSpec
from app.contracts.manifest import ToolManifest
from app.contracts.results import ResultEnvelope
from app.contracts.tasks import ErrorInfo, TaskEnvelope
from app.core.config_manager import REPO_ROOT, Settings
from app.integrations.integration_registry import get_adapter
from app.runtime import DRIVERS
from app.runtime.base import NetworkIsolationUnavailable
from app.runtime.sandbox_runtime import SandboxUnavailable
from app.security import network_access_policies, tool_isolation

GUEST_TOOL_DIR = "/opt/uip/tool"
GUEST_VENV_DIR = "/opt/uip/venv"


def _refused(task: TaskEnvelope, code: str, msg: str) -> ResultEnvelope:
    return ResultEnvelope(task_id=task.task_id, tool_id=task.tool_id, tool_version=task.tool_version,
                          attempt=task.attempt, status="failed", error=ErrorInfo(code, msg, False))


def _entrypoint_path(entry: str | None) -> Path | None:
    """Resolve the manifest entrypoint to an absolute path (manifest paths are repo-relative)."""
    if not entry:
        return None
    p = Path(entry)
    return p if p.is_absolute() else (REPO_ROOT / p).resolve()


def _ro_binds(entry: Path | None, tool_id: str) -> list[tuple[str, str]]:
    """The only host paths visible inside an untrusted tool's sandbox: its code dir and its own virtualenv."""
    binds: list[tuple[str, str]] = []
    tool_venv = REPO_ROOT / "runtime" / "envs" / tool_id
    if tool_venv.joinpath("bin").is_dir():
        binds.append((str(tool_venv.resolve()), GUEST_VENV_DIR))
    if entry is not None:
        # Expose the tool's own directory (not the whole repo) so its sibling modules import correctly.
        binds.append((str(entry.parent.resolve()), GUEST_TOOL_DIR))
    return binds


async def execute(settings: Settings, task: TaskEnvelope, manifest: ToolManifest, secret_env: dict[str, str],
                  should_cancel) -> tuple[ProcessOutcome | None, ResultEnvelope]:
    try:
        tool_isolation.check(manifest)
        policy = network_access_policies.decide(manifest, settings.network_mode)
        adapter = get_adapter(manifest.adapter.get("type", ""))
        driver_key = tool_isolation.driver_key(manifest)
        driver_cls = DRIVERS.get(driver_key)
        if driver_cls is None:
            raise LookupError(f"runtime {driver_key!r} not implemented")
    except (tool_isolation.IsolationRefused, network_access_policies.NetworkBlocked) as e:
        return None, _refused(task, e.code, str(e))
    except LookupError as e:
        return None, _refused(task, "unsupported_tool", str(e))

    res = manifest.resources
    entry = _entrypoint_path(manifest.data["run"].get("entrypoint"))
    args = adapter.build_args(task, manifest.data)
    workdir = str(settings.data_dir / "work" / task.task_id / str(task.attempt))
    trusted = tool_isolation.is_trusted(manifest)

    if trusted:
        argv = [str(entry), *args] if entry else list(args)
    else:
        # Inside the sandbox the entrypoint is a data file (not +x), so it is always handed to an interpreter that
        # comes from the tool's own read-only virtualenv (or the platform interpreter for non-generated payloads).
        if entry is not None:
            guest_script = f"{GUEST_TOOL_DIR}/{entry.name}"
            if manifest.runtime == "python":
                argv = [f"{GUEST_VENV_DIR}/bin/python", guest_script, *args]
            elif manifest.runtime in ("node", "typescript"):
                argv = [f"{GUEST_VENV_DIR}/bin/node", guest_script, *args]
            elif manifest.runtime == "shell":
                argv = ["/bin/sh", guest_script, *args]
            else:
                argv = [guest_script, *args]
        else:
            argv = list(args)

    spec = RuntimeSpec(tool_id=manifest.id, entrypoint=str(entry) if entry else None, args=argv,
                       env=secret_env, workdir=workdir, timeout_seconds=task.timeout_seconds,
                       limits=ResourceLimits(cpu_seconds=res.get("cpu_seconds", 300), memory_mb=res.get("memory_mb", 1024),
                                             max_processes=res.get("max_processes", 64),
                                             max_file_mb=res.get("disk_mb", 512)),
                       network=policy, trust=manifest.trust,
                       ro_binds=_ro_binds(entry, manifest.id) if not trusted else [])

    if trusted:
        # In-process drivers expect a real interpreter path, not the sandbox guest path.
        if manifest.runtime == "python" and entry is not None:
            spec.args = [str(entry), *args]
        driver = driver_cls(allow_without_netns=(manifest.runtime == "python" and sys.executable is not None))
    else:
        driver = driver_cls()

    try:
        outcome = await driver.execute(spec, should_cancel)
    except (NetworkIsolationUnavailable, RuntimeEnvironmentMissing, SandboxUnavailable) as e:
        return None, _refused(task, getattr(e, "code", "isolation_unavailable"), str(e))
    except FileNotFoundError as e:
        return None, _refused(task, "entrypoint_missing", str(e))
    return outcome, adapter.parse_output(task, manifest.data, outcome)
