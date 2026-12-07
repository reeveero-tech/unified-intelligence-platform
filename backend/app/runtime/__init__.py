"""Runtime drivers. Implemented in phase 1: base (ProcessRuntime), python_runtime, cli_runtime.
Other drivers (node, go, rust, java, dotnet, php, shell, docker, webapp, external_api) remain specifications.
DRIVERS maps manifest run.runtime -> driver class."""
from app.runtime.cli_runtime import CliRuntime
from app.runtime.python_runtime import PythonRuntime

DRIVERS = {"python": PythonRuntime, "cli": CliRuntime}
