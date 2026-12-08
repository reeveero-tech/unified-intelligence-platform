"""
Component: McpAdapter (integrations/mcp_adapter)
Status: IMPLEMENTED (phase 7): runs a Model Context Protocol server over stdio and calls one of its tools.

Manifest shape (adapter):
  type: mcp
  transport: stdio
  command: ["RUNTIME:/envs/<tool>/bin/python", "-m", "some_mcp_server"]
  tool: search_pubmed                 # the MCP tool to call
  arguments: {term: {input: term}, retmax: {literal: "3"}}
  init_timeout_seconds: 60
  call_timeout_seconds: 60

Protocol: JSON-RPC 2.0, one JSON object per line on the server's stdin/stdout. Handshake is
initialize → notifications/initialized → tools/call. The server runs as a child process with a scrubbed
environment and rlimits; when the manifest declares no internet it is wrapped in `unshare -rn`. The process is
always terminated in `cleanup`, including on timeout or cancellation.
Tests: tests/unit/test_mcp_adapter.py (scripted server), tests/integration/test_mcp_tool.py (real server, opt-in)
"""
from __future__ import annotations

import asyncio
import json
import os
import resource
import shutil
import signal
import time
from pathlib import Path

from app.contracts.adapter import CancelCheck, ProcessOutcome
from app.contracts.results import Artifact, ResultEnvelope
from app.contracts.tasks import ErrorInfo, TaskEnvelope
from app.integrations.base_adapter import AdapterError, BaseAdapter, resolve_command, with_loopback

SAFE_ENV_KEYS = ("PATH", "LANG", "LC_ALL", "TZ", "HOME")
PROTOCOL_VERSION = "2024-11-05"


async def _read_message(stream: asyncio.StreamReader, timeout: float) -> dict:
    line = await asyncio.wait_for(stream.readline(), timeout=timeout)
    if not line:
        raise AdapterError("MCP server closed the stream", "transport_error")
    try:
        return json.loads(line)
    except json.JSONDecodeError as e:
        raise AdapterError(f"MCP server sent non-JSON: {line[:200]!r}", "output_invalid") from e


async def _rpc(proc: asyncio.subprocess.Process, payload: dict, timeout: float, *, expect_reply: bool = True) -> dict | None:
    proc.stdin.write((json.dumps(payload) + "\n").encode())
    await proc.stdin.drain()
    if not expect_reply:
        return None
    return await _read_message(proc.stdout, timeout)


class McpAdapter(BaseAdapter):
    adapter_type = "mcp"
    owns_execution = True

    def _spec(self, manifest: dict) -> dict:
        spec = manifest.get("adapter") or {}
        if spec.get("transport", "stdio") != "stdio":
            raise AdapterError("only the stdio MCP transport is implemented", "unsupported_tool")
        if not spec.get("command") or not spec.get("tool"):
            raise AdapterError("mcp adapter needs `command` and `tool`", "input_invalid")
        return spec

    def validate(self, task: TaskEnvelope, manifest: dict) -> None:
        super().validate(task, manifest)
        self._spec(manifest)

    def _arguments(self, task: TaskEnvelope, spec: dict) -> dict:
        args = {}
        for name, src in (spec.get("arguments") or {}).items():
            if "input" in src:
                if src["input"] in task.inputs:
                    args[name] = task.inputs[src["input"]]
            elif "literal" in src:
                args[name] = src["literal"]
        return args

    async def execute(self, task: TaskEnvelope, manifest: dict, workdir: Path, should_cancel: CancelCheck,
                      secret_env: dict[str, str] | None = None, settings=None) -> tuple[ProcessOutcome, ResultEnvelope]:
        spec = self._spec(manifest)
        runtime_dir = getattr(settings, "runtime_dir", Path("runtime"))
        argv = resolve_command([str(p) for p in spec["command"]], Path(runtime_dir))
        if not Path(argv[0]).exists() and shutil.which(argv[0]) is None:
            raise AdapterError(f"MCP server executable not found: {argv[0]}", "runtime_unavailable")
        env = {k: os.environ[k] for k in SAFE_ENV_KEYS if k in os.environ}
        env["MCP_LOG_LEVEL"] = "ERROR"
        env.update({str(k): str(v) for k, v in (spec.get("env") or {}).items()})   # declared, non-secret config
        env.update({k: v for k, v in (secret_env or {}).items()})
        egress = bool((manifest.get("network") or {}).get("requires_internet"))
        if not egress:
            if shutil.which("unshare") and os.environ.get("UIP_MCP_ALLOW_NETNS", "1") == "1":
                argv = with_loopback(argv)
        limits = (manifest.get("resources") or {})
        mem = int(limits.get("memory_mb", 512)) * 1024 * 1024
        cpu = int(limits.get("cpu_seconds", 120))

        def _limits() -> None:  # runs in the child
            resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
            resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
            resource.setrlimit(resource.RLIMIT_NOFILE, (512, 512))

        started = time.monotonic()
        proc = await asyncio.create_subprocess_exec(*argv, cwd=str(workdir), env=env, stdin=asyncio.subprocess.PIPE,
                                                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                                                    preexec_fn=_limits, start_new_session=True)
        init_timeout = float(spec.get("init_timeout_seconds", 60))
        call_timeout = float(spec.get("call_timeout_seconds", 60))
        envelope = ResultEnvelope(task_id=task.task_id, tool_id=task.tool_id, tool_version=task.tool_version,
                                  attempt=task.attempt, status="succeeded",
                                  network_isolation="egress:declared" if egress else "netns")
        stdout_text, stderr_text, timed_out = "", "", False
        try:
            init = await _rpc(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                     "params": {"protocolVersion": PROTOCOL_VERSION, "capabilities": {},
                                                "clientInfo": {"name": "uip", "version": "0.1"}}}, init_timeout)
            if not init or "error" in (init or {}):
                raise AdapterError(f"MCP initialize failed: {(init or {}).get('error')}", "setup_failed")
            await _rpc(proc, {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}, 5,
                       expect_reply=False)
            listing = await _rpc(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}, init_timeout)
            self._check_arguments(spec, listing, self._arguments(task, spec))
            if await should_cancel():
                raise asyncio.CancelledError
            result = await _rpc(proc, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                       "params": {"name": spec["tool"], "arguments": self._arguments(task, spec)}},
                                call_timeout)
            if result is None or "error" in (result or {}):
                raise AdapterError(f"MCP tool call failed: {(result or {}).get('error')}", "tool_error")
            payload = result.get("result") or {}
            texts = [c.get("text", "") for c in payload.get("content", []) if c.get("type") == "text"]
            stdout_text = "\n".join(texts) or json.dumps(payload)
            envelope.artifacts = [Artifact(type="text", value=stdout_text),
                                  Artifact(type="json", value={k: v for k, v in payload.items() if k != "content"})]
            if payload.get("isError"):
                envelope.status, envelope.error = "failed", ErrorInfo("tool_error", stdout_text[:500], False)
        except asyncio.CancelledError:
            envelope.status, envelope.error = "cancelled", ErrorInfo("cancelled", "cancelled by request")
        except asyncio.TimeoutError:
            timed_out = True
            envelope.status, envelope.error = "timed_out", ErrorInfo("timeout", "MCP call exceeded its timeout", True)
        except AdapterError as e:
            envelope.status, envelope.error = "failed", ErrorInfo(e.code, str(e)[:500], False)
        finally:
            if proc.returncode is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    await asyncio.wait_for(proc.wait(), 5)
                except asyncio.TimeoutError:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
            try:
                stderr_text = (await asyncio.wait_for(proc.stderr.read(), 2)).decode(errors="replace")[:5000]
            except (asyncio.TimeoutError, ValueError):
                stderr_text = ""
        outcome = ProcessOutcome(exit_code=proc.returncode, stdout=stdout_text[:200000], stderr=stderr_text,
                                 duration_ms=int((time.monotonic() - started) * 1000), timed_out=timed_out,
                                 network_isolation=envelope.network_isolation)
        return outcome, envelope

    @staticmethod
    def _check_arguments(spec: dict, listing: dict | None, arguments: dict) -> None:
        """The server publishes each tool's inputSchema: missing/unknown arguments are refused before the call."""
        tools = ((listing or {}).get("result") or {}).get("tools") or []
        match = next((t for t in tools if t.get("name") == spec["tool"]), None)
        if match is None:
            raise AdapterError(f"MCP server does not expose tool {spec['tool']!r}", "unsupported_tool")
        schema = match.get("inputSchema") or {}
        required = list(schema.get("required") or [])
        props = list((schema.get("properties") or {}).keys())
        missing = [r for r in required if r not in arguments]
        if missing:
            raise AdapterError(f"{spec['tool']} requires {missing}", "input_invalid")
        unknown = [k for k in arguments if props and k not in props]
        if unknown:
            raise AdapterError(f"{spec['tool']} does not accept {unknown}", "input_invalid")

    async def health(self, manifest: dict, settings) -> dict:
        spec = manifest.get("adapter") or {}
        cmd = resolve_command([str(p) for p in spec.get("command", [])], Path(getattr(settings, "runtime_dir", "runtime")))
        return {"ok": bool(cmd) and (Path(cmd[0]).exists() or shutil.which(cmd[0]) is not None),
                "command": cmd[0] if cmd else None}
