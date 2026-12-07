"""
Component: ProcessRuntime base (runtime/base)
Status: IMPLEMENTED (phase 1).
Spawns a process with asyncio.create_subprocess_exec (argument vector, NEVER a shell), a scrubbed environment,
a per-attempt working directory, rlimits (CPU seconds, address space, open files), its own process group,
output caps, a wall-clock timeout and cooperative cancellation (polled every 0.25s, kills the whole group).
Network: when policy.allow_egress is False the command is wrapped in `unshare -rn` (empty network namespace).
If namespaces are unavailable the runtime refuses unless the caller allows it (builtin tools only).
Tests: tests/integration/test_runtime.py
"""
from __future__ import annotations

import asyncio
import os
import resource
import shutil
import signal
import subprocess
import time
from functools import lru_cache

from app.contracts.adapter import CancelCheck, ProcessOutcome, RuntimeSpec

SAFE_ENV_KEYS = ("PATH", "LANG", "LC_ALL", "TZ")


@lru_cache
def netns_available() -> bool:
    exe = shutil.which("unshare")
    if not exe:
        return False
    try:
        return subprocess.run([exe, "-rn", "true"], capture_output=True, timeout=5).returncode == 0
    except Exception:  # noqa: BLE001
        return False


class NetworkIsolationUnavailable(RuntimeError):
    code = "isolation_unavailable"


class ProcessRuntime:
    runtime_id = "process"

    def __init__(self, allow_without_netns: bool = False) -> None:
        self.allow_without_netns = allow_without_netns

    def command(self, spec: RuntimeSpec) -> list[str]:
        raise NotImplementedError  # concrete drivers (python, cli, ...) define the interpreter/binary

    async def execute(self, spec: RuntimeSpec, should_cancel: CancelCheck) -> ProcessOutcome:
        argv = self.command(spec)
        isolation = "none"
        if not spec.network.allow_egress:
            if netns_available():
                argv = ["unshare", "-rn", *argv]
                isolation = "netns"
            elif not self.allow_without_netns:
                raise NetworkIsolationUnavailable("network namespace unavailable for a no-egress tool")
        env = {k: os.environ[k] for k in SAFE_ENV_KEYS if k in os.environ}
        env.update(spec.env)
        os.makedirs(spec.workdir, exist_ok=True)
        lim = spec.limits

        def _limits() -> None:
            resource.setrlimit(resource.RLIMIT_CPU, (lim.cpu_seconds, lim.cpu_seconds))
            mem = lim.memory_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
            resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))

        start = time.monotonic()
        proc = await asyncio.create_subprocess_exec(*argv, cwd=spec.workdir, env=env, stdin=asyncio.subprocess.DEVNULL,
                                                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                                                    preexec_fn=_limits, start_new_session=True)
        comm = asyncio.ensure_future(proc.communicate())
        timed_out = cancelled = False
        deadline = start + spec.timeout_seconds
        while not comm.done():
            await asyncio.wait({comm}, timeout=0.25)
            if comm.done():
                break
            if time.monotonic() >= deadline:
                timed_out = True
            elif await should_cancel():
                cancelled = True
            if timed_out or cancelled:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                break
        out, err = await comm
        cap = lim.max_output_bytes
        truncated = len(out) > cap or len(err) > cap
        return ProcessOutcome(exit_code=proc.returncode, stdout=out[:cap].decode(errors="replace"),
                              stderr=err[:cap].decode(errors="replace"),
                              duration_ms=int((time.monotonic() - start) * 1000), timed_out=timed_out,
                              cancelled=cancelled, truncated=truncated, network_isolation=isolation)
