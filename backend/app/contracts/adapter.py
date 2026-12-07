"""
Contract: ToolAdapter and RuntimeDriver protocols.
Develop: concrete adapters in app/integrations, drivers in app/runtime.
Connects: tools.adapter_framework, tools.tool_execution_manager
Tests: protocol conformance test for each registered adapter/driver.
"""
from __future__ import annotations
from typing import Protocol
from .tasks import TaskEnvelope
from .results import ResultEnvelope

class RuntimeDriver(Protocol):
    runtime_id: str
    async def prepare(self, manifest: dict) -> None: ...
    async def execute(self, command: list[str], env: dict, workdir: str, timeout: int) -> dict: ...
    async def cancel(self, task_id: str) -> None: ...

class ToolAdapter(Protocol):
    adapter_type: str
    async def build_invocation(self, task: TaskEnvelope, manifest: dict) -> dict: ...
    async def parse_output(self, task: TaskEnvelope, outcome: dict) -> ResultEnvelope: ...
    async def health_check(self, manifest: dict) -> bool: ...
