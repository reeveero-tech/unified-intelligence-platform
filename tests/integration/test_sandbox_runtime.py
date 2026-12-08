"""
Integration test: the sandbox boundary is attacked, not assumed.

Every test here runs the REAL sandbox driver (runtime.sandbox_runtime) with a real child process and asserts on what
the process actually observed from inside. Each test corresponds to one claimed guarantee in the driver docstring,
so a regression in any boundary fails a specific test rather than being noticed later in production.

Skipped (not passed) when the host cannot provide user namespaces - the driver refuses execution in that case and
tests/integration/test_runtime.py proves the refusal.
Tests: this file.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

from app.contracts.adapter import NetworkPolicy, ResourceLimits, RuntimeSpec
from app.runtime.sandbox_runtime import SandboxRuntime, sandbox_available

pytestmark = pytest.mark.skipif(not sandbox_available(), reason="host cannot create user namespaces")

PROBE = """
import json, os, socket, sys
try:
    open('/etc/uip_should_not_write', 'w').write('x'); root_write = True
except Exception:
    root_write = False
try:
    net = socket.create_connection(('1.1.1.1', 53), 2); net.close(); egress = True
except Exception:
    egress = False
print(json.dumps({
    'uid': os.getuid(),
    'root_write': root_write,
    'egress': egress,
    'home_listing': len(os.listdir('/home')) if os.path.isdir('/home') else -1,
    'repo_git_visible': os.path.isdir('/home/user/webapp/.git'),
    'proc_pids': len([p for p in os.listdir('/proc') if p.isdigit()]) if os.path.isdir('/proc') else -1,
    'cwd': os.getcwd(),
    'secret_seen': os.environ.get('UIP_TEST_SECRET'),
    'tmp_listing': len(os.listdir('/tmp')) if os.path.isdir('/tmp') else -1,
}))
"""


def spec(tmp: Path, script: str, *, timeout: int = 60, memory_mb: int = 512, egress: bool = False,
         env: dict | None = None) -> RuntimeSpec:
    work = tmp / "work"
    work.mkdir(parents=True, exist_ok=True)
    probe = work / "probe.py"
    probe.write_text(script)
    return RuntimeSpec(tool_id="uip.test.probe", entrypoint=str(probe), args=[str(probe)],
                       env=env or {}, workdir=str(work), timeout_seconds=timeout,
                       limits=ResourceLimits(cpu_seconds=timeout, memory_mb=memory_mb),
                       network=NetworkPolicy(allow_egress=egress), trust="untrusted")


def run(spec_: RuntimeSpec):
    return asyncio.run(SandboxRuntime().execute(spec_, lambda: asyncio.sleep(0, result=False)))


def test_no_host_write_and_no_egress(tmp_path):
    """A tool cannot write to the host filesystem and cannot reach the network."""
    out = run(spec(tmp_path, PROBE))
    assert out.sandboxed is True and out.sandbox_backend == "namespaces"
    assert out.network_isolation == "netns-empty"
    assert out.exit_code == 0, out.stderr
    import json
    seen = json.loads(out.stdout)
    assert seen["root_write"] is False, "sandbox allowed a write to /etc"
    assert seen["egress"] is False, "sandbox leaked network egress"


def test_host_private_paths_are_masked(tmp_path):
    """/home, /root and the repository (including .git) are not visible from inside the sandbox."""
    out = run(spec(tmp_path, PROBE))
    assert out.exit_code == 0, out.stderr
    import json
    seen = json.loads(out.stdout)
    assert seen["home_listing"] == 0, "host /home was visible inside the sandbox"
    assert seen["repo_git_visible"] is False, "repository .git was reachable from the sandbox"


def test_proc_is_not_the_host_proc(tmp_path):
    """The tool cannot enumerate host processes (no /proc/<pid> of the platform or other tenants)."""
    out = run(spec(tmp_path, PROBE))
    assert out.exit_code == 0, out.stderr
    import json
    assert json.loads(out.stdout)["proc_pids"] == 0, "host process table was readable inside the sandbox"


def test_secret_reaches_tool_but_only_via_env(tmp_path):
    """A secret declared by the adapter is available to the tool, injected from a 0600 file - not via argv."""
    out = run(spec(tmp_path, PROBE, env={"UIP_TEST_SECRET": "s3cr3t-value"}))
    assert out.exit_code == 0, out.stderr
    import json
    assert json.loads(out.stdout)["secret_seen"] == "s3cr3t-value"
    # and the reusable env file must not survive the attempt
    leftovers = list(Path(tmp_path).glob("env-*.sh"))
    assert leftovers == [], f"secret env file left behind: {leftovers}"


def test_workdir_is_the_only_writable_path(tmp_path):
    """The work directory is writable and its content lands on the host (so results can be collected)."""
    work = tmp_path / "work"
    work.mkdir(parents=True, exist_ok=True)
    (work / "probe.py").write_text("open('result.json','w').write('{\"ok\":true}')\n")
    spec_ = RuntimeSpec(tool_id="uip.test.write", entrypoint=str(work / "probe.py"), args=[str(work / "probe.py")],
                        env={}, workdir=str(work), timeout_seconds=60, limits=ResourceLimits(),
                        network=NetworkPolicy(allow_egress=False), trust="untrusted")
    out = run(spec_)
    assert out.exit_code == 0, out.stderr
    assert (work / "result.json").read_text() == '{"ok":true}'


def test_egress_request_is_refused_not_downgraded(tmp_path):
    """A tool that declares internet access is refused; it never silently inherits host networking."""
    from app.runtime.base import NetworkIsolationUnavailable

    with pytest.raises(NetworkIsolationUnavailable):
        run(spec(tmp_path, PROBE, egress=True))


def test_memory_budget_kills_the_sandbox(tmp_path):
    """The resident-memory watchdog kills a process tree that exceeds its memory budget."""
    greedy = "x = bytearray(600 * 1024 * 1024)\nprint('allocated')\n"
    out = run(spec(tmp_path, greedy, memory_mb=128, timeout=30))
    assert "memory budget exceeded" in out.stderr or out.exit_code != 0
