"""Unit tests: egress proxy allowlist enforcement (deny-by-default, 403/407) and decision logging."""
import asyncio, base64

from app.network.egress_proxy import EgressProxy, TaskGrant, host_allowed


def test_allowlist_matching():
    assert host_allowed("api.github.com", ["*.github.com"]) and not host_allowed("evil.com", ["*.github.com"])


def test_proxy_denies_unlisted_and_unauthenticated_and_logs():
    async def main():
        events = []

        async def sink(ev):
            events.append(ev)
        p = EgressProxy(sink)
        p.grant("tok", TaskGrant("t1", "tool.x", "p1", "u1", ["allowed.example"]))
        srv = await asyncio.start_server(p.handle, "127.0.0.1", 0)
        port = srv.sockets[0].getsockname()[1]

        async def req(target, auth):
            r, w = await asyncio.open_connection("127.0.0.1", port)
            h = f"CONNECT {target} HTTP/1.1\r\nHost: {target}\r\n"
            if auth:
                h += "Proxy-Authorization: Basic " + base64.b64encode(auth.encode()).decode() + "\r\n"
            w.write((h + "\r\n").encode())
            await w.drain()
            line = await r.readline()
            w.close()
            return line.decode()
        assert " 403 " in await req("evil.example:443", "task:tok")
        assert " 407 " in await req("allowed.example:443", None)
        srv.close()
        return events
    ev = asyncio.run(main())
    assert ev[0]["decision"] == "deny" and ev[0]["task_id"] == "t1" and ev[0]["host"] == "evil.example"
    assert ev[1]["decision"] == "deny" and ev[1]["task_id"] is None
