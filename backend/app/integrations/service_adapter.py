"""
Component: ServiceAdapter (integrations/service_adapter)
Status: IMPLEMENTED (phase 7): supervises a short-lived HTTP service for one task.

Manifest shape (adapter):
  type: service
  start: ["RUNTIME:/envs/<tool>/bin/python", "-m", "http.server", "8765"]
  port: 8765
  health: {path: "/", expect_status: 200, timeout_seconds: 20}
  request: {method: GET, path: "/", timeout_seconds: 10}
  stop_timeout_seconds: 5

Isolation detail: a service that binds 127.0.0.1 cannot be probed from the parent namespace when it runs inside
`unshare -rn`, so the driver (start → bring loopback up → poll health → issue the request → stop) runs INSIDE the
same namespace and reports one JSON line back. That keeps the task's service fully isolated while still letting the
platform read its answer.
Tests: tests/unit/test_service_adapter.py (real local http.server process)
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
import time
from pathlib import Path

from app.contracts.adapter import CancelCheck, ProcessOutcome
from app.contracts.results import Artifact, ResultEnvelope
from app.contracts.tasks import ErrorInfo, TaskEnvelope
from app.integrations.base_adapter import AdapterError, BaseAdapter, resolve_command

DRIVER = r'''
import json, os, subprocess, sys, time, urllib.request
port = os.environ["UIP_SVC_PORT"]; health = os.environ["UIP_SVC_HEALTH"]
expect = int(os.environ.get("UIP_SVC_EXPECT", "200")); htimeout = float(os.environ.get("UIP_SVC_HTIMEOUT", "20"))
method = os.environ.get("UIP_SVC_METHOD", "GET"); path = os.environ.get("UIP_SVC_PATH", "/")
rtimeout = float(os.environ.get("UIP_SVC_RTIMEOUT", "10"))
try:  # inside `unshare -rn` the loopback interface exists but is down; harmless when not isolated
    subprocess.run(["ip", "link", "set", "lo", "up"], check=False, capture_output=True, timeout=5)
except Exception:
    pass
proc = subprocess.Popen(sys.argv[1:])
def call(p, timeout):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{port}{p}", method=method)
            with urllib.request.urlopen(req, timeout=2) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except Exception as e:
            last = type(e).__name__
            time.sleep(0.25)
    return None, last
status, _ = call(health, htimeout)
if status is None or status != expect:
    print(json.dumps({"ok": False, "reason": "unhealthy", "health_status": status, "exit": proc.poll()}))
    proc.terminate(); sys.exit(3)
status, body = call(path, rtimeout)
print(json.dumps({"ok": True, "status": status, "body": (body or "")[:200000]}))
proc.terminate()
try:
    proc.wait(5)
except Exception:
    proc.kill()
'''


class ServiceAdapter(BaseAdapter):
    adapter_type = "service"
    owns_execution = True

    def _spec(self, manifest: dict) -> dict:
        spec = manifest.get("adapter") or {}
        if not spec.get("start"):
            raise AdapterError("service adapter needs `start`", "input_invalid")
        if not spec.get("health"):
            raise AdapterError("service adapter needs a `health` probe", "input_invalid")
        if not spec.get("port") and not spec["health"].get("port"):
            raise AdapterError("service adapter needs a `port`", "input_invalid")
        return spec

    def validate(self, task: TaskEnvelope, manifest: dict) -> None:
        super().validate(task, manifest)
        self._spec(manifest)

    async def execute(self, task: TaskEnvelope, manifest: dict, workdir: Path, should_cancel: CancelCheck,
                      secret_env: dict[str, str] | None = None, settings=None) -> tuple[ProcessOutcome, ResultEnvelope]:
        import sys

        spec = self._spec(manifest)
        runtime_dir = getattr(settings, "runtime_dir", Path("runtime"))
        server = resolve_command([str(p) for p in spec["start"]], Path(runtime_dir))
        if not Path(server[0]).exists() and shutil.which(server[0]) is None:
            raise AdapterError(f"service executable not found: {server[0]}", "runtime_unavailable")
        env = {k: os.environ[k] for k in ("PATH", "LANG", "LC_ALL", "TZ") if k in os.environ}
        env.update({k: v for k, v in (secret_env or {}).items()})
        health = spec["health"]
        env.update({"UIP_SVC_PORT": str(int(spec.get("port") or health["port"])),
                    "UIP_SVC_HEALTH": str(health.get("path", "/")),
                    "UIP_SVC_EXPECT": str(health.get("expect_status", 200)),
                    "UIP_SVC_HTIMEOUT": str(health.get("timeout_seconds", 20)),
                    "UIP_SVC_METHOD": str((spec.get("request") or {}).get("method", "GET")),
                    "UIP_SVC_PATH": str((spec.get("request") or {}).get("path", "/")),
                    "UIP_SVC_RTIMEOUT": str((spec.get("request") or {}).get("timeout_seconds", 10))})
        driver = [sys.executable, "-c", DRIVER, *server]
        isolated = (not (manifest.get("network") or {}).get("requires_internet")
                    and shutil.which("unshare") and os.environ.get("UIP_SERVICE_ALLOW_NETNS", "1") == "1")
        argv = ["unshare", "-rn", *driver] if isolated else driver
        started = time.monotonic()
        proc = await asyncio.create_subprocess_exec(*argv, cwd=str(workdir), env=env, stdin=asyncio.subprocess.DEVNULL,
                                                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                                                    start_new_session=True)
        envelope = ResultEnvelope(task_id=task.task_id, tool_id=task.tool_id, tool_version=task.tool_version,
                                  attempt=task.attempt, status="succeeded",
                                  network_isolation="netns" if isolated else "host")
        out = b""
        try:
            budget = float(health.get("timeout_seconds", 20)) + float((spec.get("request") or {}).get("timeout_seconds", 10)) + 15
            while True:
                if await should_cancel():
                    os.killpg(proc.pid, signal.SIGTERM)
                    envelope.status, envelope.error = "cancelled", ErrorInfo("cancelled", "cancelled while running")
                    break
                try:
                    out, _ = await asyncio.wait_for(proc.communicate(), timeout=1)
                    break
                except asyncio.TimeoutError:
                    if time.monotonic() - started > budget:
                        os.killpg(proc.pid, signal.SIGKILL)
                        envelope.status = "timed_out"
                        envelope.error = ErrorInfo("timeout", "service did not finish within its budget", True)
                        out, _ = await proc.communicate()
                        break
        finally:
            if proc.returncode is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        report: dict = {}
        for line in (out or b"").decode(errors="replace").splitlines():
            try:
                report = json.loads(line)
            except json.JSONDecodeError:
                continue
        if envelope.status == "succeeded":
            if report.get("ok"):
                body = report.get("body") or ""
                envelope.artifacts = [Artifact(type="text", value=body),
                                      Artifact(type="json", value={"http_status": report.get("status"),
                                                                   "service": manifest["id"]})]
                if not 200 <= int(report.get("status") or 0) < 300:
                    envelope.status = "failed"
                    envelope.error = ErrorInfo("http_status", f"HTTP {report.get('status')}", False)
            else:
                envelope.status = "failed"
                envelope.error = ErrorInfo("service_unhealthy",
                                           f"service did not answer {health.get('path', '/')} "
                                           f"(health_status={report.get('health_status')}, exit={report.get('exit')})",
                                           False)
        body_text = report.get("body") or ""
        outcome = ProcessOutcome(exit_code=proc.returncode, stdout=body_text[:200000],
                                 stderr="", duration_ms=int((time.monotonic() - started) * 1000),
                                 timed_out=envelope.status == "timed_out",
                                 network_isolation=envelope.network_isolation)
        return outcome, envelope

    async def health(self, manifest: dict, settings) -> dict:
        cmd = resolve_command([str(p) for p in (manifest.get("adapter") or {}).get("start", [])],
                              Path(getattr(settings, "runtime_dir", "runtime")))
        return {"ok": bool(cmd) and (Path(cmd[0]).exists() or shutil.which(cmd[0]) is not None)}
