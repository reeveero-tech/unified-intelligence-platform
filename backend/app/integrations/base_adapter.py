"""
Component: BaseAdapter (integrations/base_adapter)
Status: IMPLEMENTED (phase 7): the adapter lifecycle every adapter type shares.

The master order requires validate / prepare / execute / collect / health / cancel / cleanup. Not every adapter needs
all of them, so this base class gives each phase a defined default and adapters override what they use:

  validate(task, manifest)          input contract check (default: the manifest's own input schema)
  prepare(task, manifest, workdir)  fetch/build/start whatever the execution needs
  build_args(...) / execute(...)    one of the two execution shapes (argv for the process runtime, or owner-run)
  parse_output(...)                 ResultEnvelope from the raw outcome
  collect(...)                      extra artifacts (files the tool wrote)
  health(manifest, settings)        a readiness probe that does not need a task
  cancel() / cleanup()              release what prepare started; keep the evidence

`owns_execution = True` means the adapter runs its own transport (HTTP, MCP stdio, supervised service) and returns a
(ProcessOutcome, ResultEnvelope) pair instead of an argv for the process runtime.
Tests: tests/unit/test_adapter_lifecycle.py
"""
from __future__ import annotations

from pathlib import Path

from app.contracts.adapter import CancelCheck, ProcessOutcome, RuntimeSpec
from app.contracts.results import ResultEnvelope
from app.contracts.tasks import TaskEnvelope
from app.integrations.input_mapping import InputError, validate_inputs


class AdapterError(RuntimeError):
    code = "adapter_error"

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        if code:
            self.code = code


class BaseAdapter:
    adapter_type = "base"
    owns_execution = False

    def validate(self, task: TaskEnvelope, manifest: dict) -> None:
        try:
            validate_inputs(manifest["inputs"], task.inputs)
        except InputError as e:
            raise AdapterError(str(e), "input_invalid") from e

    async def prepare(self, task: TaskEnvelope, manifest: dict, workdir: Path) -> None:
        return None

    def build_args(self, task: TaskEnvelope, manifest: dict) -> list[str]:
        raise AdapterError(f"adapter {self.adapter_type} does not build an argv", "unsupported_tool")

    async def execute(self, task: TaskEnvelope, manifest: dict, workdir: Path,
                      should_cancel: CancelCheck) -> tuple[ProcessOutcome, ResultEnvelope]:
        raise AdapterError(f"adapter {self.adapter_type} cannot execute on its own", "unsupported_tool")

    def parse_output(self, task: TaskEnvelope, manifest: dict, outcome: ProcessOutcome) -> ResultEnvelope:
        raise AdapterError(f"adapter {self.adapter_type} does not parse process output", "unsupported_tool")

    async def collect(self, task: TaskEnvelope, manifest: dict, workdir: Path) -> list[str]:
        return []

    async def health(self, manifest: dict, settings) -> dict:
        return {"ok": False, "reason": f"adapter {self.adapter_type} has no health probe"}

    async def cancel(self, task_id: str) -> None:
        return None

    async def cleanup(self, task_id: str) -> None:
        return None


def resolve_command(command: list[str], runtime_dir: Path) -> list[str]:
    """Expand `RUNTIME:` in an adapter command (same rule as manifest run.entrypoint)."""
    out = []
    for part in command:
        if part.startswith("RUNTIME:"):
            out.append(str(runtime_dir / part[len("RUNTIME:"):].lstrip("/")))
        else:
            out.append(part)
    return out


def with_loopback(argv: list[str]) -> list[str]:
    """`unshare -rn` gives an empty namespace whose loopback is DOWN; a local service still needs 127.0.0.1."""
    return ["unshare", "-rn", "sh", "-c", 'ip link set lo up 2>/dev/null || true; exec "$@"', "sh", *argv]


def render_template(template: str, task: TaskEnvelope) -> str:
    """Replace `{input_name}` with the task's input value; unknown names are a validation error, not empty text."""
    out = template
    for name, value in task.inputs.items():
        out = out.replace("{" + name + "}", str(value))
    if "{" in out and "}" in out:
        start = out.index("{")
        end = out.find("}", start)
        raise AdapterError(f"url/header template references unknown input {out[start:end + 1]!r}", "input_invalid")
    return out


__all__ = ["BaseAdapter", "AdapterError", "resolve_command", "render_template", "with_loopback", "RuntimeSpec"]
