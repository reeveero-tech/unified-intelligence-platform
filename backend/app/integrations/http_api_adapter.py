"""
Component: HttpApiAdapter (integrations/http_api_adapter)
Status: IMPLEMENTED (phase 7): calls an HTTP API declared by the manifest.

Manifest shape (adapter):
  type: http_api
  request:
    method: GET|POST
    url: "https://host/path"          # host must be in network.declared_destinations
    query:  {name: {input: x} | {literal: "y"}}
    headers:{name: {literal: "z"} | {input: x} | {secret: SECRET_NAME}}
    body:   {input: x} | {literal: {...}}     # JSON body for POST
    timeout_seconds: 20
  response:
    parser: json|text
    artifacts: [{path: "meta.count", type: "json"|"text"}]

Egress is enforced here, not only declared: an https URL whose host is not listed in the manifest's
`network.declared_destinations` is refused before any socket is opened. Secrets are resolved by the worker and passed
as `secret_env`; they never appear in the task inputs or raw output.
Tests: tests/unit/test_http_api_adapter.py (stub transport), tests/integration/test_adapter_e2e.py (live API, opt-in)
"""
from __future__ import annotations

import ipaddress
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

from app.contracts.adapter import CancelCheck, ProcessOutcome
from app.contracts.results import Artifact, ResultEnvelope
from app.contracts.tasks import ErrorInfo, TaskEnvelope
from app.integrations.base_adapter import AdapterError, BaseAdapter
import json

from app.integrations.output_mapping import OutputError, map_output

ALLOWED_METHODS = {"GET", "POST"}


def _host_allowed(url: str, declared: list[str]) -> bool:
    host = urlparse(url).hostname or ""
    if not host:
        return False
    if any(ch in host for ch in " \t\r\n"):
        return False
    try:  # a literal IP must be declared exactly
        ipaddress.ip_address(host)
        return host in declared
    except ValueError:
        pass
    return host in declared


class HttpApiAdapter(BaseAdapter):
    adapter_type = "http_api"
    owns_execution = True

    def _request_spec(self, task: TaskEnvelope, manifest: dict) -> dict:
        spec = (manifest.get("adapter") or {}).get("request") or {}
        method = str(spec.get("method", "GET")).upper()
        if method not in ALLOWED_METHODS:
            raise AdapterError(f"method {method} is not allowed for http_api tools", "unsupported_tool")
        url = spec.get("url")
        if not isinstance(url, str) or not urlparse(url).scheme == "https":
            raise AdapterError("adapter.request.url must be an https URL", "input_invalid")
        declared = list((manifest.get("network") or {}).get("declared_destinations") or [])
        if not _host_allowed(url, declared):
            raise AdapterError(f"{urlparse(url).hostname} is not in network.declared_destinations", "network_blocked")
        return {**spec, "method": method, "url": url}

    def validate(self, task: TaskEnvelope, manifest: dict) -> None:
        super().validate(task, manifest)
        self._request_spec(task, manifest)

    async def execute(self, task: TaskEnvelope, manifest: dict, workdir: Path, should_cancel: CancelCheck,
                      secret_env: dict[str, str] | None = None,
                      settings=None) -> tuple[ProcessOutcome, ResultEnvelope]:
        spec = self._request_spec(task, manifest)
        params, headers, body = {}, {}, None
        for name, src in (spec.get("query") or {}).items():
            if "input" in src:
                if src["input"] in task.inputs:
                    params[name] = str(task.inputs[src["input"]])
            elif "literal" in src:
                params[name] = str(src["literal"])
        for name, src in (spec.get("headers") or {}).items():
            if "literal" in src:
                headers[name] = str(src["literal"])
            elif "input" in src and src["input"] in task.inputs:
                headers[name] = str(task.inputs[src["input"]])
            elif "secret" in src:
                value = (secret_env or {}).get(src["secret"])
                if not value:
                    raise AdapterError(f"secret {src['secret']} is not available", "secret_missing")
                headers[name] = value
        if spec.get("body"):
            if "literal" in spec["body"]:
                body = spec["body"]["literal"]
            elif "input" in spec["body"] and spec["body"]["input"] in task.inputs:
                body = task.inputs[spec["body"]["input"]]
            else:
                raise AdapterError("adapter.request.body references an unknown input", "input_invalid")
        timeout = float(spec.get("timeout_seconds", 20))
        started = time.monotonic()
        env = ResultEnvelope(task_id=task.task_id, tool_id=task.tool_id, tool_version=task.tool_version,
                             attempt=task.attempt, status="succeeded", network_isolation="egress:allowlisted")
        status_code, text, error = None, "", None
        try:
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
                if await should_cancel():
                    return (ProcessOutcome(exit_code=None, stdout="", stderr="", duration_ms=0, cancelled=True,
                                           network_isolation="egress:allowlisted"),
                            ResultEnvelope(task_id=task.task_id, tool_id=task.tool_id, tool_version=task.tool_version,
                                           attempt=task.attempt, status="cancelled",
                                           error=ErrorInfo("cancelled", "cancelled before the request"),
                                           network_isolation="egress:allowlisted"))
                resp = await client.request(spec["method"], spec["url"], params=params or None, headers=headers or None,
                                            json=body if body is not None else None)
                status_code, text = resp.status_code, resp.text
        except httpx.TimeoutException:
            env.status, env.error = "timed_out", ErrorInfo("timeout", f"no response within {timeout}s", True)
        except httpx.HTTPError as e:
            env.status, env.error = "failed", ErrorInfo("transport_error", f"{type(e).__name__}: {e}", True)
        if env.status == "succeeded":
            if status_code is None or not 200 <= status_code < 300:
                env.status = "failed"
                env.error = ErrorInfo("http_status", f"HTTP {status_code}: {text[:300]}", False)
            else:
                spec_out = (manifest.get("adapter") or {}).get("response") or {"parser": "text"}
                try:
                    env.artifacts = (map_output({"parser": "text_stdout"}, text)
                                     if spec_out.get("parser") == "text"
                                     else _select(text, spec_out.get("artifacts") or []))
                except (OutputError, KeyError, ValueError, json.JSONDecodeError) as e:
                    env.status, env.error = "failed", ErrorInfo("output_invalid", str(e), False)
        duration = int((time.monotonic() - started) * 1000)
        outcome = ProcessOutcome(exit_code=0 if env.status == "succeeded" else (status_code or 1), stdout=text[:200000],
                                 stderr=(env.error.message if env.error else ""), duration_ms=duration,
                                 timed_out=env.status == "timed_out", network_isolation="egress:allowlisted")
        env.artifacts.append(Artifact(type="json", value={"http_status": status_code, "request_url": spec["url"]}))
        return outcome, env

    async def health(self, manifest: dict, settings) -> dict:
        spec = (manifest.get("adapter") or {}).get("health") or {}
        if not spec.get("url"):
            return {"ok": False, "reason": "no health probe declared"}
        declared = list((manifest.get("network") or {}).get("declared_destinations") or [])
        if not _host_allowed(spec["url"], declared):
            return {"ok": False, "reason": "health url host is not allowlisted"}
        try:
            async with httpx.AsyncClient(timeout=float(spec.get("timeout_seconds", 10))) as c:
                r = await c.request(spec.get("method", "GET"), spec["url"])
            ok = r.status_code == int(spec.get("expect_status", 200))
            return {"ok": ok, "status": r.status_code}
        except httpx.HTTPError as e:
            return {"ok": False, "reason": f"{type(e).__name__}: {e}"}


def _select(text: str, artifacts: list[dict]) -> list[Artifact]:
    data = json.loads(text)
    out: list[Artifact] = [Artifact(type="json", value=data)]
    for m in artifacts:
        cur = data
        for part in str(m["path"]).split("."):
            cur = cur.get(part) if isinstance(cur, dict) else None
        if cur is not None:
            out.append(Artifact(type=m.get("type", "text"), value=cur))
    return out
