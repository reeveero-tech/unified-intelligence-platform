"""Security gate: bounded output, venv refusal, unified retry policy (no DB/Redis needed)."""
import asyncio, resource, sys

import pytest

from app.contracts.adapter import NetworkPolicy, ResourceLimits, RuntimeSpec
from app.orchestration.retry_manager import decide
from app.runtime.base import ProcessRuntime
from app.runtime.python_runtime import PythonRuntime, RuntimeEnvironmentMissing


class _Shell(ProcessRuntime):
    def command(self, spec):
        return [sys.executable, "-c", spec.args[0]]


async def _never():
    return False


def _spec(code, cap=1000, tmp="/tmp/uipt"):
    return RuntimeSpec(tool_id="t", entrypoint=None, args=[code], env={}, workdir=tmp, timeout_seconds=60,
                       limits=ResourceLimits(cpu_seconds=60, memory_mb=2048, max_output_bytes=cap),
                       network=NetworkPolicy(allow_egress=True), trust="builtin")


def test_large_output_is_streamed_with_bounded_memory():
    # child writes 400 MiB; parent must keep only `cap` bytes and not grow RSS by hundreds of MiB
    code = "import sys\nb=b'x'*(1<<20)\nfor _ in range(400): sys.stdout.buffer.write(b)"
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    out = asyncio.run(_Shell(allow_without_netns=True).execute(_spec(code, cap=4096), _never))
    grew_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - before
    assert out.exit_code == 0 and out.truncated and len(out.stdout) == 4096
    assert grew_kb < 64 * 1024, f"parent RSS grew {grew_kb} KiB"


def test_child_never_blocks_on_full_pipe_stderr():
    code = "import sys\nsys.stderr.buffer.write(b'e'*(20<<20)); print('done')"
    out = asyncio.run(_Shell(allow_without_netns=True).execute(_spec(code, cap=100), _never))
    assert out.exit_code == 0 and out.stdout.strip() == "done" and out.truncated


def test_non_builtin_python_tool_without_venv_is_refused():
    with pytest.raises(RuntimeEnvironmentMissing):
        PythonRuntime().interpreter("no.such.tool", trust="verified")
    assert PythonRuntime().interpreter("no.such.tool", trust="builtin") == sys.executable


@pytest.mark.parametrize("policy,code,attempt,mx,exp", [
    ({"retry_on": ["worker_lost"]}, "worker_lost", 1, 3, True),
    ({"retry_on": ["timeout"]}, "worker_lost", 1, 3, False),   # worker_lost not declared -> no retry
    ({"retry_on": ["worker_lost"]}, "worker_lost", 3, 3, False),
    ({}, "nonzero_exit", 1, 3, False),
])
def test_retry_policy_is_manifest_driven(policy, code, attempt, mx, exp):
    assert decide(policy, code, attempt, mx) is exp
