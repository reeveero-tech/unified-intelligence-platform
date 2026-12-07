"""
Component: EgressProxy (network/egress_proxy)
Status: IMPLEMENTED. HTTP/HTTPS forward proxy (CONNECT + absolute-URI HTTP) that ENFORCES a per-task allowlist.
Deny by default: a request whose host is not in the task's declared_destinations is answered 403 and never dialled.
Every decision (allowed or denied) is passed to a sink -> network_requests rows (task, tool, project, user).
Tools that need egress run in a netns with NO route except to this proxy (HTTP(S)_PROXY env); tools that need none
run in an empty netns (runtime/base). The proxy identifies the task by Proxy-Authorization: Basic task:<token>.
Tests: tests/unit/test_egress_proxy.py
"""
from __future__ import annotations

import asyncio
import base64
import fnmatch
import time
from dataclasses import dataclass, field
from typing import Awaitable, Callable

Sink = Callable[[dict], Awaitable[None]]


def host_allowed(host: str, allowlist: list[str]) -> bool:
    host = host.lower().rstrip(".")
    return any(fnmatch.fnmatch(host, p.lower()) for p in allowlist)


@dataclass
class TaskGrant:
    task_id: str
    tool_id: str
    project_id: str
    user_id: str
    allowlist: list[str]


@dataclass
class EgressProxy:
    sink: Sink
    grants: dict[str, TaskGrant] = field(default_factory=dict)  # token -> grant

    def grant(self, token: str, g: TaskGrant) -> None:
        self.grants[token] = g

    def revoke(self, token: str) -> None:
        self.grants.pop(token, None)

    async def _record(self, g: TaskGrant | None, method: str, host: str, port: int, decision: str, reason: str) -> None:
        await self.sink({"task_id": g and g.task_id, "tool_id": g and g.tool_id, "project_id": g and g.project_id,
                         "user_id": g and g.user_id, "method": method, "host": host, "port": port,
                         "decision": decision, "reason": reason, "at": time.time()})

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 15)
        except Exception:  # noqa: BLE001
            writer.close()
            return
        lines = head.decode(errors="replace").split("\r\n")
        method, target, _ = (lines[0].split(" ") + ["", ""])[:3]
        headers = {l.split(":", 1)[0].lower(): l.split(":", 1)[1].strip() for l in lines[1:] if ":" in l}
        g = None
        auth = headers.get("proxy-authorization", "")
        if auth.lower().startswith("basic "):
            try:
                token = base64.b64decode(auth[6:]).decode().split(":", 1)[1]
                g = self.grants.get(token)
            except Exception:  # noqa: BLE001
                g = None
        if method == "CONNECT":
            host, _, p = target.rpartition(":")
            port = int(p or 443)
        else:
            rest = target.split("://", 1)[-1].split("/", 1)[0]
            host, _, p = rest.partition(":")
            port = int(p or 80)
        if g is None:
            await self._record(None, method, host, port, "deny", "no valid task grant")
            writer.write(b"HTTP/1.1 407 Proxy Authentication Required\r\nContent-Length: 0\r\n\r\n")
        elif not host_allowed(host, g.allowlist):
            await self._record(g, method, host, port, "deny", "destination not in allowlist")
            writer.write(b"HTTP/1.1 403 Forbidden\r\nX-UIP-Egress: denied\r\nContent-Length: 0\r\n\r\n")
        else:
            await self._record(g, method, host, port, "allow", "allowlisted")
            try:
                ur, uw = await asyncio.wait_for(asyncio.open_connection(host, port), 15)
            except Exception as e:  # noqa: BLE001
                writer.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n")
                await writer.drain()
                writer.close()
                return
            if method == "CONNECT":
                writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            else:
                fwd = [l for l in lines if not l.lower().startswith("proxy-")]
                uw.write("\r\n".join(fwd).encode() + b"\r\n\r\n" if not head.endswith(b"\r\n\r\n") else
                         ("\r\n".join(fwd)).encode())
            await writer.drain()
            await asyncio.gather(_pipe(reader, uw), _pipe(ur, writer), return_exceptions=True)
            return
        await writer.drain()
        writer.close()


async def _pipe(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
    try:
        while data := await r.read(65536):
            w.write(data)
            await w.drain()
    finally:
        w.close()
