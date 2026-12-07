"""
Component: PythonRuntime (runtime/python_runtime)
Status: IMPLEMENTED (phase 1): runs `<python> <entrypoint> <args...>`. Interpreter = runtime/envs/<tool-id>/bin/python
when a per-tool venv exists (created by the installation manager, phase 4), else the platform interpreter
(builtin tools only - enforced by tool_execution_manager).
Tests: tests/integration/test_runtime.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from app.contracts.adapter import RuntimeSpec
from app.core.config_manager import REPO_ROOT
from app.runtime.base import ProcessRuntime


class PythonRuntime(ProcessRuntime):
    runtime_id = "python"

    def interpreter(self, tool_id: str) -> str:
        venv = REPO_ROOT / "runtime" / "envs" / tool_id / "bin" / "python"
        return str(venv) if venv.exists() else sys.executable

    def command(self, spec: RuntimeSpec) -> list[str]:
        if not spec.entrypoint or not Path(spec.entrypoint).is_file():
            raise FileNotFoundError(f"entrypoint not found for {spec.tool_id}")
        return [self.interpreter(spec.tool_id), spec.entrypoint, *spec.args]
