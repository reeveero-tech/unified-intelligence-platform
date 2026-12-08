"""
Component: PythonRuntime (runtime/python_runtime)
Status: IMPLEMENTED (phase 1): runs `<python> <entrypoint> <args...>`. Interpreter = runtime/envs/<tool-id>/bin/python
when a per-tool venv exists. The platform interpreter is used ONLY for trust=builtin tools; any other tool without
its venv is refused with RuntimeEnvironmentMissing (never runs in the shared platform environment).
Tests: tests/integration/test_runtime.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from app.contracts.adapter import RuntimeSpec
import os

from app.core.config_manager import REPO_ROOT
from app.runtime.base import ProcessRuntime


class RuntimeEnvironmentMissing(RuntimeError):
    code = "runtime_unavailable"


class PythonRuntime(ProcessRuntime):
    runtime_id = "python"

    def interpreter(self, tool_id: str, trust: str = "builtin") -> str:
        runtime_dir = Path(os.environ.get("UIP_RUNTIME_DIR", REPO_ROOT / "runtime"))
        venv = runtime_dir / "envs" / tool_id / "bin" / "python"
        if venv.exists():
            return str(venv)
        if trust == "builtin":
            return sys.executable
        raise RuntimeEnvironmentMissing(f"{tool_id}: per-tool venv missing at {venv}; refusing platform interpreter")

    def command(self, spec: RuntimeSpec) -> list[str]:
        if not spec.entrypoint or not Path(spec.entrypoint).is_file():
            raise FileNotFoundError(f"entrypoint not found for {spec.tool_id}")
        return [self.interpreter(spec.tool_id, getattr(spec, "trust", "external")), spec.entrypoint, *spec.args]
