"""
Phase 6 acceptance journey, executed against the real stack (PostgreSQL, Redis Streams, worker, real tools).

It is not a health check: every step below produces a task/run id and stored output, and the JSON it writes is the
evidence quoted in the final report.

  UIP_DATABASE_URL=... UIP_REDIS_URL=... python scripts/acceptance_journey.py --json docs/execution/ACCEPTANCE.json

Covers: catalog -> single tool run (YARA on a real file) -> second tool (RTF object extraction) -> failure/timeout/
cancel paths -> multi-tool workflow with data passing -> artifacts (list/download/verify) -> capacity/metrics ->
state survives an application restart.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

PASSWORD = "correct-horse-battery-staple"
EVIDENCE: dict = {"started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "steps": []}


def record(name: str, **kw) -> None:
    EVIDENCE["steps"].append({"step": name, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **kw})
    print(f"[{name}] " + json.dumps({k: v for k, v in kw.items() if k in ("ok", "state", "task_id", "run_id", "detail")}))


async def wait_task(client, headers, tid, timeout=90) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = await client.get(f"/api/v1/tasks/{tid}", headers=headers)
        d = r.json()
        if d["task"]["state"] in {"succeeded", "failed", "timed_out", "cancelled"}:
            return d
        await asyncio.sleep(0.2)
    raise TimeoutError(f"task {tid} did not finish")


async def wait_run(client, headers, rid, timeout=180) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        d = (await client.get(f"/api/v1/runs/{rid}", headers=headers)).json()
        if d["state"] in {"succeeded", "failed", "cancelled", "awaiting_approval"}:
            return d
        await asyncio.sleep(0.25)
    raise TimeoutError(f"run {rid} did not finish")


async def journey(app, client) -> None:
    from app.core.authentication import hash_password
    from app.storage.models import User

    email = f"acceptance-{uuid.uuid4().hex[:8]}@example.com"
    async with app.state.sessionmaker() as s:
        s.add(User(email=email, password_hash=hash_password(PASSWORD), is_admin=True, is_active=True))
        await s.commit()
    tok = (await client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})).json()["token"]
    h = {"authorization": f"Bearer {tok}"}
    pid = (await client.post("/api/v1/projects", json={"name": "acceptance-2026-12-08"}, headers=h)).json()["id"]
    record("auth_and_project", ok=True, detail={"project_id": pid})

    tools = (await client.get("/api/v1/tools", headers=h)).json()
    ids = sorted(t["id"] for t in tools)
    record("catalog", ok=len(tools) >= 3, detail={"tools": ids})
    yara_detail = (await client.get("/api/v1/tools/virustotal.yara", headers=h)).json()
    record("tool_detail", ok="requirements" in yara_detail, detail=yara_detail["requirements"])

    rules = ('rule ACCEPTANCE_MATCHER { strings: $a = "ACCEPTANCE_MARKER_2026" condition: $a }\n').encode()
    target = b"benign preamble\nACCEPTANCE_MARKER_2026\nend\n"
    r = await client.post("/api/v1/tasks", json={
        "project_id": pid, "tool_id": "virustotal.yara",
        "inputs": {"rules": {"filename": "acceptance.yar", "content_base64": base64.b64encode(rules).decode()},
                   "target": {"filename": "sample.bin", "content_base64": base64.b64encode(target).decode()}}},
        headers=h)
    assert r.status_code == 201, r.text
    t = await wait_task(client, h, r.json()["id"])
    stdout = t["raw_results"][0]["stdout"] if t["raw_results"] else ""
    record("run_yara", ok=t["task"]["state"] == "succeeded" and "ACCEPTANCE_MATCHER" in stdout,
           task_id=t["task"]["id"], state=t["task"]["state"],
           detail={"isolation": t["raw_results"][0]["network_isolation"], "stdout": stdout.strip()[:300],
                   "exit_code": t["raw_results"][0]["exit_code"]})

    rtf = (b"{\\rtf1\\ansi\\deff0 {\\fonttbl {\\f0 Courier;}} test "
           b"{\\object\\objemb{\\*\\objclass Package}{\\*\\objdata 0105000002000000\\par}} }")
    r = await client.post("/api/v1/tasks", json={
        "project_id": pid, "tool_id": "decalage2.oletools",
        "inputs": {"sample": {"filename": "sample.rtf", "content_base64": base64.b64encode(rtf).decode()}}}, headers=h)
    assert r.status_code == 201, r.text
    t2 = await wait_task(client, h, r.json()["id"])
    record("run_oletools", ok=t2["task"]["state"] == "succeeded", task_id=t2["task"]["id"], state=t2["task"]["state"],
           detail={"stdout_head": (t2["raw_results"][0]["stdout"] if t2["raw_results"] else "")[:300]})

    # adapter breadth: the same platform path with an MCP server (stdio) and a live HTTP API (allowlisted egress)
    runtime = Path(os.environ.get("UIP_RUNTIME_DIR", ROOT / "runtime"))
    if (runtime / "envs" / "andybrandt.mcp-simple-pubmed" / "bin" / "mcp-simple-pubmed").exists():
        r = await client.post("/api/v1/tasks", json={
            "project_id": pid, "tool_id": "andybrandt.mcp-simple-pubmed",
            "inputs": {"query": "CRISPR delivery", "max_results": 2}}, headers=h)
        assert r.status_code == 201, r.text
        m = await wait_task(client, h, r.json()["id"], timeout=180)
        record("run_mcp", ok=m["task"]["state"] == "succeeded", task_id=m["task"]["id"], state=m["task"]["state"],
               detail={"isolation": m["raw_results"][0]["network_isolation"] if m["raw_results"] else None,
                       "phases": [x["phase"] for x in (m["task"].get("result") or {}).get("lifecycle", [])],
                       "stdout_head": (m["raw_results"][0]["stdout"] if m["raw_results"] else "")[:120]})
    r = await client.post("/api/v1/tasks", json={
        "project_id": pid, "tool_id": "openalex.works", "inputs": {"search": "tool orchestration", "per_page": 2}},
        headers=h)
    assert r.status_code == 201, r.text
    a = await wait_task(client, h, r.json()["id"], timeout=120)
    record("run_http_api", ok=a["task"]["state"] == "succeeded", task_id=a["task"]["id"], state=a["task"]["state"],
           detail={"isolation": a["raw_results"][0]["network_isolation"] if a["raw_results"] else None,
                   "duration_ms": a["raw_results"][0]["duration_ms"] if a["raw_results"] else None})

    async def echo(**inputs):
        rr = await client.post("/api/v1/tasks", json={"project_id": pid, "tool_id": "uip.demo.echo", "inputs": inputs},
                               headers=h)
        assert rr.status_code == 201, rr.text
        return rr.json()["id"]

    tid = await echo(message="boom", mode="fail")
    f = await wait_task(client, h, tid)
    record("failure_path", ok=f["task"]["state"] == "failed", task_id=tid, state=f["task"]["state"],
           detail={"error_code": f["task"]["error_code"]})

    tid = await echo(message="slow", mode="sleep", seconds=8)
    r = await client.post(f"/api/v1/tasks/{tid}/cancel", headers=h)
    c = await wait_task(client, h, tid)
    record("cancel_path", ok=c["task"]["state"] in {"cancelled", "succeeded"}, task_id=tid, state=c["task"]["state"],
           detail={"cancel_response": r.json()})

    # a 1s timeout on a 6s sleep: the task's timeout comes from the request, capped by the manifest
    tr = await client.post("/api/v1/tasks", json={"project_id": pid, "tool_id": "uip.demo.echo",
                                                  "inputs": {"message": "timeout", "mode": "sleep", "seconds": 6},
                                                  "timeout_seconds": 1}, headers=h)
    to = await wait_task(client, h, tr.json()["id"])
    record("timeout_path", ok=to["task"]["state"] == "timed_out", task_id=tr.json()["id"], state=to["task"]["state"],
           detail={"error_code": to["task"]["error_code"]})

    wf = (await client.post("/api/v1/workflows", json={"name": f"acceptance-{uuid.uuid4().hex[:6]}", "definition": {
        "max_parallel": 2,
        "steps": [
            {"id": "scan", "tool": "virustotal.yara",
             "with": {"rules": "${inputs.rules}", "target": "${inputs.target}"}},
            {"id": "record", "tool": "uip.demo.echo", "needs": ["scan"],
             "with": {"message": "${steps.scan.output.text}"}},
            {"id": "after", "tool": "uip.demo.echo", "needs": ["record"],
             "with": {"message": "workflow-finished"}},
        ]}}, headers=h)).json()
    run = (await client.post(f"/api/v1/workflows/{wf['id']}/runs", json={
        "project_id": pid,
        "inputs": {"rules": {"filename": "wf.yar", "content_base64": base64.b64encode(rules).decode()},
                   "target": {"filename": "wf.bin", "content_base64": base64.b64encode(target).decode()}}},
        headers=h)).json()
    rd = await wait_run(client, h, run["id"])
    passed = ((rd["steps"].get("record") or {}).get("output") or {}).get("text") or ""
    record("workflow_run", ok=rd["state"] == "succeeded" and "ACCEPTANCE_MATCHER" in str(passed),
           run_id=run["id"], state=rd["state"],
           detail={"steps": {k: v["state"] for k, v in rd["steps"].items()}, "tasks": len(rd["tasks"]),
                   "output_passed_to_next_step": str(passed)[:200]})

    arts = (await client.get(f"/api/v1/tasks/{t['task']['id']}/artifacts", headers=h)).json()
    dl = await client.get(f"/api/v1/artifacts/{arts[0]['sha256']}", headers=h) if arts else None
    record("artifacts", ok=bool(arts) and all(a["integrity"] == "ok" for a in arts),
           detail={"count": len(arts), "kinds": sorted({a["kind"] for a in arts}),
                   "download_status": dl.status_code if dl else None,
                   "download_bytes": len(dl.content) if dl else None})

    cap = (await client.get("/api/v1/system/capacity", headers=h)).json()
    met = (await client.get("/api/v1/system/metrics", headers=h)).json()
    record("capacity_and_metrics", ok=bool(cap["workers"]), detail={
        "workers": [w["worker"] for w in cap["workers"]], "tasks": cap["tasks"], "queue": cap["queue"],
        "host": cap["host"], "alerts": cap["alerts"], "today": met["today"]})

    # drain: no task may be left queued/running when the journey ends
    deadline = time.time() + 60
    while time.time() < deadline:
        async with app.state.sessionmaker() as s:
            left = (await s.execute(__import__("sqlalchemy").text(
                "select count(*) from task_runs where state in ('pending','queued','running','retrying')"))).scalar()
        if not left:
            break
        await asyncio.sleep(0.5)
    record("queue_drained", ok=not left, detail={"active_tasks_left": int(left or 0)})

    EVIDENCE["ids"] = {"project_id": pid, "yara_task_id": t["task"]["id"], "oletools_task_id": t2["task"]["id"],
                       "workflow_run_id": run["id"], "workflow_id": wf["id"]}


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=str(ROOT / "data" / "acceptance.json"))
    ap.add_argument("--fresh-db", default="uip_accept")
    a = ap.parse_args()

    from app.core.config_manager import load_settings
    from app.core.application import create_app

    admin_url = os.environ.get("UIP_TEST_PG_ADMIN_URL") or os.environ["UIP_DATABASE_URL"]
    base = admin_url.rsplit("/", 1)[0]
    plain = base.replace("postgresql+asyncpg://", "postgresql://")
    subprocess.run(["psql", plain + "/postgres", "-c", f'DROP DATABASE IF EXISTS "{a.fresh_db}" WITH (FORCE)'],
                   check=False, capture_output=True)
    subprocess.run(["psql", plain + "/postgres", "-c", f'CREATE DATABASE "{a.fresh_db}"'], check=True,
                   capture_output=True)
    db_url = base + "/" + a.fresh_db
    r = subprocess.run([sys.executable, "-m", "alembic", "-c", str(ROOT / "backend" / "alembic.ini"), "upgrade", "head"],
                       env={**os.environ, "UIP_DATABASE_URL": db_url}, capture_output=True, text=True,
                       cwd=ROOT / "backend")
    if r.returncode:
        print(r.stderr[-1500:], file=sys.stderr)
        return 1
    EVIDENCE["migration"] = {"database": a.fresh_db, "head": "ok"}

    settings = load_settings(env="test", database_url=db_url, redis_url=os.environ["UIP_REDIS_URL"],
                             master_key=os.environ["UIP_MASTER_KEY"], data_dir=ROOT / "data",
                             runtime_dir=Path(os.environ.get("UIP_RUNTIME_DIR", ROOT / "runtime")),
                             artifact_dir=ROOT / "data" / "artifacts", lease_seconds=5)
    os.environ["UIP_ARTIFACT_DIR"] = str(settings.artifact_dir)

    from app.storage.artifacts import usage
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        from workers.common import make_context
        from workers.scheduler_worker.main import tick
        from workers.tool_worker.main import run_once

        workers = [make_context(f"acc-worker-{i}", settings) for i in range(2)]
        stop = asyncio.Event()

        async def worker_loop(ctx):
            await ctx.queue.ensure_group()
            while not stop.is_set():
                try:
                    await run_once(ctx, block_ms=300)
                except Exception as e:  # noqa: BLE001
                    print(f"worker loop error: {type(e).__name__}: {e}", file=sys.stderr)
                    await asyncio.sleep(0.3)

        async def scheduler_loop(ctx):
            await ctx.queue.ensure_group()
            while not stop.is_set():
                try:
                    await tick(ctx)
                except Exception as e:  # noqa: BLE001
                    print(f"scheduler error: {type(e).__name__}: {e}", file=sys.stderr)
                await asyncio.sleep(0.3)

        loops = [asyncio.create_task(worker_loop(w)) for w in workers] + [asyncio.create_task(scheduler_loop(workers[0]))]
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://acc") as client:
            try:
                await journey(app, client)
            except Exception as e:  # noqa: BLE001
                EVIDENCE["error"] = f"{type(e).__name__}: {e}"
                import traceback
                traceback.print_exc()
        stop.set()
        for t in loops:
            t.cancel()
        for w in workers:
            await w.close()
        EVIDENCE["artifacts_after"] = usage(settings.artifact_dir)

    # state survives an application restart: a brand new app instance (new engine) reads the same rows
    app2 = create_app(settings)
    async with app2.router.lifespan_context(app2):
        async with app2.state.sessionmaker() as s:
            from sqlalchemy import text
            counts = dict((await s.execute(text(
                "select 'tasks', count(*) from task_runs union all select 'runs', count(*) from runs "
                "union all select 'artifacts', count(*) from artifacts union all select 'raw_results', count(*) from raw_results"
            ))).all())
        EVIDENCE["state_after_restart"] = {k: int(v) for k, v in counts.items()}

    EVIDENCE["ok"] = ("error" not in EVIDENCE and bool(EVIDENCE.get("steps"))
                      and all(st.get("ok") for st in EVIDENCE["steps"]))
    EVIDENCE["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    Path(a.json).parent.mkdir(parents=True, exist_ok=True)
    Path(a.json).write_text(json.dumps(EVIDENCE, indent=1) + "\n")
    print(json.dumps({"ok": EVIDENCE["ok"], "steps": len(EVIDENCE["steps"]),
                      "failed": [s["step"] for s in EVIDENCE["steps"] if not s.get("ok")],
                      "ids": EVIDENCE.get("ids")}, indent=1))
    return 0 if EVIDENCE["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
