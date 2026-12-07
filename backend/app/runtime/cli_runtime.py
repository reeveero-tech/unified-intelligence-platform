"""
Component: CliRuntime (runtime/cli_runtime)
Status: IMPLEMENTED (phase 1): runs a prebuilt binary `<entrypoint> <args...>` with the shared ProcessRuntime
guarantees (no shell, rlimits, netns, timeout, cancel). Used for Go/Rust/compiled tools once built (phase 4).
Tests: tests/integration/test_runtime.py::test_cli_runtime_runs_binary
"""
from __future__ import annotations

import os

from app.contracts.adapter import RuntimeSpec
from app.runtime.base import ProcessRuntime


class CliRuntime(ProcessRuntime):
    runtime_id = "cli"

    def command(self, spec: RuntimeSpec) -> list[str]:
        if not spec.entrypoint or not os.access(spec.entrypoint, os.X_OK):
            raise FileNotFoundError(f"executable entrypoint not found for {spec.tool_id}")
        return [spec.entrypoint, *spec.args]
