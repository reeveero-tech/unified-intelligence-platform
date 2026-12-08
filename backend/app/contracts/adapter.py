"""
Contract: RuntimeDriver and ToolAdapter protocols plus the data they exchange.
Status: IMPLEMENTED (phase 1) - fixes audit finding F-01 (ProcessOutcome/RuntimeSpec were undefined).

Flow: ToolAdapter.build_args(task, manifest) -> list[str] (never a shell string)
      RuntimeDriver.execute(RuntimeSpec, should_cancel) -> ProcessOutcome
      ToolAdapter.parse_output(task, manifest, outcome) -> ResultEnvelope
Connects: tools.tool_execution_manager, runtime.*, integrations.*
Tests: tests/integration/test_contracts.py, tests/integration/test_runtime.py
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Awaitable, Callable, Protocol

from .results import ResultEnvelope
from .tasks import TaskEnvelope


@dataclass
class ResourceLimits:
    cpu_seconds: int = 300
    memory_mb: int = 1024
    max_output_bytes: int = 1_000_000
    max_processes: int = 64
    max_file_mb: int = 512


@dataclass
class NetworkPolicy:
    allow_egress: bool
    declared_destinations: list[str] = field(default_factory=list)


@dataclass
class RuntimeSpec:
    tool_id: str
    entrypoint: str | None          # absolute path resolved by registry (None for pure binaries)
    args: list[str]                 # argument vector, never interpreted by a shell
    env: dict[str, str]
    workdir: str
    timeout_seconds: int
    limits: ResourceLimits
    network: NetworkPolicy
    trust: str = "external"
    # Read-only bind mounts exposed to the sandbox as (host_path, guest_path). The tool's code directory and its
    # per-tool virtualenv are exposed this way; nothing else of the host is reachable (phase 3 sandbox runtime).
    ro_binds: list[tuple[str, str]] = field(default_factory=list)
    sandbox_root: str | None = None   # caller-provided private mount namespace root (else derived from workdir)


@dataclass
class ProcessOutcome:
    exit_code: int | None
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool = False
    cancelled: bool = False
    truncated: bool = False
    network_isolation: str = "unknown"   # netns | netns-empty | none | unknown
    sandboxed: bool = False              # True only when a real isolation boundary was applied
    sandbox_backend: str = "none"        # namespaces | docker | gvisor | none


CancelCheck = Callable[[], Awaitable[bool]]


class RuntimeDriver(Protocol):
    runtime_id: str

    async def execute(self, spec: RuntimeSpec, should_cancel: CancelCheck) -> ProcessOutcome: ...


class ToolAdapter(Protocol):
    adapter_type: str

    def build_args(self, task: TaskEnvelope, manifest: dict) -> list[str]: ...

    def parse_output(self, task: TaskEnvelope, manifest: dict, outcome: ProcessOutcome) -> ResultEnvelope: ...
