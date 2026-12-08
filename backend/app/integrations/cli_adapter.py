"""
Component: CliAdapter (integrations/cli_adapter)
Status: IMPLEMENTED (phase 1) - declarative: everything comes from manifest.adapter (args + output), so new CLI
tools need a manifest, not code (audit F-03/F-20).
Error classification: nonzero exit -> tool_exit_nonzero; timeout -> timeout; cancel -> cancelled;
bad output -> output_invalid (not retryable).
Tests: tests/integration/test_e2e.py, tests/integration/test_contracts.py
"""
from __future__ import annotations

from app.contracts.adapter import ProcessOutcome
from app.contracts.results import ResultEnvelope
from app.contracts.tasks import ErrorInfo, TaskEnvelope
from app.integrations.base_adapter import BaseAdapter
from app.integrations.input_mapping import build_argv
from app.integrations.output_mapping import OutputError, map_output


class CliAdapter(BaseAdapter):
    adapter_type = "cli"

    def build_args(self, task: TaskEnvelope, manifest: dict) -> list[str]:
        return build_argv(manifest["adapter"]["args"], task.inputs)

    def parse_output(self, task: TaskEnvelope, manifest: dict, outcome: ProcessOutcome) -> ResultEnvelope:
        retry_on = set(manifest.get("retry", {}).get("retry_on", []))
        env = ResultEnvelope(task_id=task.task_id, tool_id=task.tool_id, tool_version=task.tool_version,
                             attempt=task.attempt, status="succeeded", network_isolation=outcome.network_isolation)
        if outcome.cancelled:
            env.status, env.error = "cancelled", ErrorInfo("cancelled", "cancelled by request")
        elif outcome.timed_out:
            env.status = "timed_out"
            env.error = ErrorInfo("timeout", f"exceeded {task.timeout_seconds}s", "timeout" in retry_on)
        elif outcome.exit_code != 0:
            env.status = "failed"
            env.error = ErrorInfo("tool_exit_nonzero", f"exit code {outcome.exit_code}: {outcome.stderr[-500:]}",
                                  "nonzero_exit" in retry_on)
        else:
            try:
                env.artifacts = map_output(manifest["adapter"]["output"], outcome.stdout)
            except OutputError as e:
                env.status, env.error = "failed", ErrorInfo("output_invalid", str(e), False)
        return env
