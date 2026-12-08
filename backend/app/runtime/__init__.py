"""Runtime drivers. DRIVERS maps manifest run.runtime -> driver class.

Implemented: base (ProcessRuntime for trusted builtins), python_runtime, cli_runtime (trusted in-process paths) and
sandbox_runtime (the isolation boundary used for every external/untrusted tool).
Status: IMPLEMENTED (phase 3) - the sandbox driver is the only path allowed for trust != builtin (security.tool_isolation).
"""
from app.runtime.cli_runtime import CliRuntime
from app.runtime.python_runtime import PythonRuntime
from app.runtime.sandbox_runtime import SandboxRuntime, sandbox_available, sandbox_backend

DRIVERS = {"python": PythonRuntime, "cli": CliRuntime, "sandbox": SandboxRuntime}

__all__ = ["DRIVERS", "CliRuntime", "PythonRuntime", "SandboxRuntime", "sandbox_available", "sandbox_backend"]
