"""MCP adapter: real stdio JSON-RPC conversation against a scripted server process (no mocks of the transport)."""
import json
import sys
import textwrap

import pytest

from app.contracts.tasks import TaskEnvelope
from app.integrations.base_adapter import AdapterError
from app.integrations.mcp_adapter import McpAdapter

SERVER = textwrap.dedent('''
    import json, sys
    def reply(i, result): print(json.dumps({"jsonrpc": "2.0", "id": i, "result": result}), flush=True)
    for line in sys.stdin:
        msg = json.loads(line)
        if msg.get("method") == "initialize":
            reply(msg["id"], {"protocolVersion": "2024-11-05", "capabilities": {}})
        elif msg.get("method") == "tools/list":
            reply(msg["id"], {"tools": [{"name": "echo", "inputSchema": {"type": "object",
                  "properties": {"text": {"type": "string"}, "n": {"type": "integer"}}, "required": ["text"]}}]})
        elif msg.get("method") == "tools/call":
            args = msg["params"]["arguments"]
            reply(msg["id"], {"content": [{"type": "text", "text": "echo:" + str(args.get("text"))}],
                              "isError": bool(args.get("text") == "fail")})
''')


@pytest.fixture
def server(tmp_path):
    script = tmp_path / "server.py"
    script.write_text(SERVER)
    return [sys.executable, str(script)]


def manifest(command, tool="echo"):
    return {
        "id": "test.mcp", "inputs": [{"name": "text", "type": "string", "required": True},
                                     {"name": "n", "type": "integer", "required": False}],
        "network": {"requires_internet": False}, "resources": {"memory_mb": 128, "cpu_seconds": 10},
        "adapter": {"type": "mcp", "transport": "stdio", "command": command, "tool": tool,
                    "arguments": {"text": {"input": "text"}, "n": {"input": "n"}},
                    "init_timeout_seconds": 10, "call_timeout_seconds": 10},
    }


def task(**inputs) -> TaskEnvelope:
    return TaskEnvelope(task_id="t1", project_id="p1", created_by="u1", tool_id="test.mcp", tool_version="1", inputs=inputs, attempt=1,
                        timeout_seconds=20)


async def test_initialize_tools_list_and_call(server, tmp_path):
    async def never_cancel():
        return False

    outcome, result = await McpAdapter().execute(task(text="hello"), manifest(server), tmp_path, never_cancel)
    assert result.status == "succeeded", result.error
    assert result.artifacts[0].value == "echo:hello"
    assert outcome.stdout == "echo:hello"   # the server is stopped after the call, so its exit code is the signal


async def test_unknown_tool_is_refused(server, tmp_path):
    async def never_cancel():
        return False
    _, result = await McpAdapter().execute(task(text="x"), manifest(server, tool="nope"), tmp_path, never_cancel)
    assert result.status == "failed" and result.error.code == "unsupported_tool"


async def test_missing_required_argument_is_refused_before_the_call(server, tmp_path):
    async def never_cancel():
        return False
    _, result = await McpAdapter().execute(
        TaskEnvelope(task_id="t", project_id="p1", created_by="u1", tool_id="test.mcp", tool_version="1", inputs={},
                     attempt=1, timeout_seconds=5), manifest(server), tmp_path, never_cancel)
    assert result.status == "failed" and result.error.code == "input_invalid"
