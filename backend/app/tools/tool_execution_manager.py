"""
Component: ToolExecutionManager (tools/tool_execution_manager)
Status: IMPLEMENTED (phase 1).
TaskEnvelope + ToolManifest -> (ProcessOutcome | None, ResultEnvelope):
  isolation check -> network policy -> adapter.build_args -> runtime driver.execute -> adapter.parse_output.
Policy refusals become failed ResultEnvelopes (not exceptions) so the state machine records them.
Tests: tests/integration/test_runtime.py, tests/integration/test_e2e.py
"""
from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path

from app.runtime.python_runtime import RuntimeEnvironmentMissing

from app.contracts.adapter import ProcessOutcome, ResourceLimits, RuntimeSpec
from app.contracts.manifest import ToolManifest
from app.contracts.results import ResultEnvelope
from app.contracts.tasks import ErrorInfo, TaskEnvelope
from app.core.config_manager import REPO_ROOT, Settings
from app.integrations.base_adapter import AdapterError
from app.integrations.integration_registry import get_adapter
from app.runtime import DRIVERS
from app.runtime.inputs import InputFileError, collect_outputs, materialize
from app.runtime.base import NetworkIsolationUnavailable
from app.security import network_access_policies, tool_isolation


def resolve_entrypoint(settings, entry: str | None) -> str | None:
    """`RUNTIME:/...` is a path inside the runtime dir (mirrors, per-tool venvs); anything else is repo-relative."""
    if not entry:
        return None
    if entry.startswith("RUNTIME:"):
        return str(settings.runtime_dir / entry[len("RUNTIME:"):].lstrip("/"))
    p = Path(entry)
    return str(p if p.is_absolute() else REPO_ROOT / entry)


def _refused(task: TaskEnvelope, code: str, msg: str) -> ResultEnvelope:
    return ResultEnvelope(task_id=task.task_id, tool_id=task.tool_id, tool_version=task.tool_version,
                          attempt=task.attempt, status="failed", error=ErrorInfo(code, msg, False))


async def execute(settings: Settings, task: TaskEnvelope, manifest: ToolManifest, secret_env: dict[str, str],
                  should_cancel) -> tuple[ProcessOutcome | None, ResultEnvelope]:
    """validate -> prepare -> execute -> parse -> collect -> cleanup, with every phase timed in the envelope.

    The adapter decides the execution shape: argv for the process runtime (`cli`, `python`) or its own transport
    (`http_api`, `mcp`, `service`, which set owns_execution).
    """
    lifecycle: list[dict] = []

    def phase(name: str, started: float, ok: bool, error: str | None = None) -> None:
        entry = {"phase": name, "ms": int((time.monotonic() - started) * 1000), "ok": ok}
        if error:
            entry["error"] = error[:300]
        lifecycle.append(entry)

    try:
        tool_isolation.check(manifest)
        policy = network_access_policies.decide(manifest, settings.network_mode)
        adapter = get_adapter(manifest.adapter.get("type", ""))
        driver_cls = None if getattr(adapter, "owns_execution", False) else DRIVERS.get(manifest.runtime)
        if not getattr(adapter, "owns_execution", False) and driver_cls is None:
            raise LookupError(f"runtime {manifest.runtime!r} not implemented")
    except (tool_isolation.IsolationRefused, network_access_policies.NetworkBlocked) as e:
        return None, _refused(task, e.code, str(e))
    except LookupError as e:
        return None, _refused(task, "unsupported_tool", str(e))

    res = manifest.resources
    workdir = settings.data_dir / "work" / task.task_id / str(task.attempt)
    workdir.mkdir(parents=True, exist_ok=True)   # adapters that run their own transport need a cwd too
    t0 = time.monotonic()
    try:
        adapter.validate(task, manifest.data)
        clean_inputs, _ = materialize(task.inputs, {i["name"]: i for i in manifest.inputs}, workdir)
        task = replace(task, inputs=clean_inputs)
    except (AdapterError, InputFileError) as e:
        return None, _refused(task, getattr(e, "code", "input_invalid"), str(e))
    phase("validate", t0, True)

    t0 = time.monotonic()
    try:
        await adapter.prepare(task, manifest.data, workdir)
    except AdapterError as e:
        phase("prepare", t0, False, str(e))
        return None, _refused(task, e.code, str(e))
    phase("prepare", t0, True)

    t0 = time.monotonic()
    try:
        if getattr(adapter, "owns_execution", False):
            outcome, result = await adapter.execute(task, manifest.data, workdir, should_cancel,
                                                    secret_env=secret_env, settings=settings)
        else:
            entry = manifest.data["run"].get("entrypoint")
            spec = RuntimeSpec(tool_id=manifest.id, entrypoint=resolve_entrypoint(settings, entry),
                               args=adapter.build_args(task, manifest.data), env=secret_env, workdir=str(workdir),
                               timeout_seconds=task.timeout_seconds,
                               limits=ResourceLimits(cpu_seconds=res.get("cpu_seconds", 300),
                                                     memory_mb=res.get("memory_mb", 1024),
                                                     max_processes=res.get("max_processes", 64),
                                                     max_file_mb=res.get("disk_mb", 512)),
                               network=policy, trust=manifest.trust)
            driver = driver_cls(allow_without_netns=manifest.trust == "builtin")
            outcome = await driver.execute(spec, should_cancel)
            result = adapter.parse_output(task, manifest.data, outcome)
    except (NetworkIsolationUnavailable, RuntimeEnvironmentMissing, AdapterError) as e:
        phase("execute", t0, False, str(e))
        return None, _refused(task, getattr(e, "code", "adapter_error"), str(e))
    except FileNotFoundError as e:
        phase("execute", t0, False, str(e))
        return None, _refused(task, "entrypoint_missing", str(e))
    phase("execute", t0, result.status in {"succeeded", "failed", "timed_out", "cancelled"}, result.error and result.error.code)

    t0 = time.monotonic()
    try:
        extra = await adapter.collect(task, manifest.data, workdir)
        if extra:
            result.artifacts.extend(extra)
        phase("collect", t0, True)
    except Exception as e:  # noqa: BLE001 - collection never changes a tool's own outcome
        phase("collect", t0, False, f"{type(e).__name__}: {e}")

    t0 = time.monotonic()
    try:
        await adapter.cleanup(task.task_id)
        phase("cleanup", t0, True)
    except Exception as e:  # noqa: BLE001
        phase("cleanup", t0, False, f"{type(e).__name__}: {e}")

    result.lifecycle = lifecycle
    return outcome, result
