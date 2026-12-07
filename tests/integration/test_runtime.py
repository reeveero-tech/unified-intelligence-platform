"""Runtime/isolation: netns blocks egress, rlimits, untrusted/container refusal, offline blocking, no shell."""
import copy
import json
from pathlib import Path

import pytest

from app.contracts.manifest import ToolManifest
from app.contracts.tasks import TaskEnvelope
from app.tools import tool_execution_manager

ROOT = Path(__file__).resolve().parents[2]
ECHO = json.loads((ROOT / "manifests/tools/uip.demo.echo.json").read_text())


def env(**inputs):
    return TaskEnvelope(task_id="rt", tool_id="t", tool_version="1", inputs=inputs, attempt=1, timeout_seconds=10,
                        project_id="p", created_by="u")


async def never():
    return False


def script_manifest(tmp_path, code, **over):
    p = tmp_path / "tool.py"
    p.write_text(code)
    d = copy.deepcopy(ECHO)
    d["run"]["entrypoint"] = str(p)
    d["adapter"] = {"type": "cli", "args": [], "output": {"parser": "text_stdout"}}
    d["inputs"] = []
    for k, v in over.items():
        d[k] = v
    return ToolManifest.from_dict(d)


async def test_network_namespace_blocks_egress(settings, tmp_path):
    code = "import socket\ntry:\n socket.create_connection(('1.1.1.1',53),timeout=2); print('CONNECTED')\nexcept OSError as e: print('BLOCKED', e.errno)\n"
    out, res = await tool_execution_manager.execute(settings, env(), script_manifest(tmp_path, code), {}, never)
    assert out.network_isolation == "netns" and out.stdout.startswith("BLOCKED")


async def test_memory_limit_enforced(settings, tmp_path):
    m = script_manifest(tmp_path, "x = bytearray(400*1024*1024)\nprint('ALLOCATED')\n", resources={"memory_mb": 128, "cpu_seconds": 10})
    out, res = await tool_execution_manager.execute(settings, env(), m, {}, never)
    assert out.exit_code != 0 and "ALLOCATED" not in out.stdout and res.status == "failed"


async def test_env_is_scrubbed(settings, tmp_path, monkeypatch):
    monkeypatch.setenv("UIP_MASTER_KEY_LEAK_CHECK", "should-not-pass")
    m = script_manifest(tmp_path, "import os\nprint(sorted(os.environ))\n")
    out, _ = await tool_execution_manager.execute(settings, env(), m, {"TOOL_SECRET": "v"}, never)
    assert "UIP_MASTER_KEY_LEAK_CHECK" not in out.stdout and "UIP_DATABASE_URL" not in out.stdout and "TOOL_SECRET" in out.stdout


@pytest.mark.parametrize("over,code", [({"trust": "untrusted"}, "isolation_unavailable"),
                                       ({"run": {"runtime": "python", "isolation": "container", "entrypoint": "x"}}, "isolation_unavailable"),
                                       ({"run": {"runtime": "go", "isolation": "process", "entrypoint": "x"}}, "unsupported_tool")])
async def test_refusals(settings, over, code):
    d = {**copy.deepcopy(ECHO), **over}
    out, res = await tool_execution_manager.execute(settings, env(message="x"), ToolManifest.from_dict(d), {}, never)
    assert out is None and res.error.code == code


async def test_offline_mode_blocks_internet_tools(settings):
    d = copy.deepcopy(ECHO)
    d["network"]["requires_internet"] = True
    out, res = await tool_execution_manager.execute(settings.model_copy(update={"network_mode": "offline"}),
                                                    env(message="x"), ToolManifest.from_dict(d), {}, never)
    assert res.error.code == "network_blocked"


async def test_shell_metacharacters_are_literal(settings):
    payload = "; touch /tmp/uip_pwned $(id) `id` | cat"
    out, res = await tool_execution_manager.execute(settings, env(message=payload), ToolManifest.from_dict(ECHO), {}, never)
    assert res.status == "succeeded" and json.loads(out.stdout)["echo"] == payload
    assert not Path("/tmp/uip_pwned").exists()
