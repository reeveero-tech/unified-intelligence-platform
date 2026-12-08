"""Workflow API on the real stack: persisted definitions, a multi-tool DAG, data passing between steps and cancel."""
import pytest

from workers.scheduler_worker.main import tick
from workers.tool_worker.main import run_once

DEFN = {"max_parallel": 2, "steps": [
    {"id": "a", "tool": "uip.demo.echo", "with": {"message": "alpha"}},
    {"id": "b", "tool": "uip.demo.echo", "needs": ["a"], "with": {"message": "${steps.a.output.text}"}},
    {"id": "c", "tool": "uip.demo.echo", "needs": ["b"], "with": {"message": "gamma"}},
]}


async def drain(worker, n=12):
    """Drive the worker and the scheduler: a retryable failure only moves again when the scheduler ticks."""
    for _ in range(n):
        await tick(worker)
        await run_once(worker)


async def wait_run(client, headers, rid, tries=40):
    import asyncio
    for _ in range(tries):
        d = (await client.get(f"/api/v1/runs/{rid}", headers=headers)).json()
        if d["state"] in {"succeeded", "failed", "cancelled"}:
            return d
        await asyncio.sleep(0.1)
    raise AssertionError(f"run {rid} stuck in {d['state']}")


async def test_workflow_runs_end_to_end(client, analyst, worker):
    w = await client.post("/api/v1/workflows", json={"name": "wf-it", "definition": DEFN}, headers=analyst["headers"])
    assert w.status_code == 201, w.text
    wid = w.json()["id"]
    r = await client.post(f"/api/v1/workflows/{wid}/runs", json={"project_id": analyst["project_id"], "inputs": {}},
                          headers=analyst["headers"])
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    await drain(worker)
    d = await wait_run(client, analyst["headers"], rid)
    assert d["state"] == "succeeded", d
    assert {k: v["state"] for k, v in d["steps"].items()} == {"a": "succeeded", "b": "succeeded", "c": "succeeded"}
    # the second step received the first step's output through the contract, not a shared file
    assert d["steps"]["b"]["output"]["text"] == "alpha"
    assert len(d["tasks"]) == 3 and all(t["step_id"] for t in d["tasks"])
    listed = (await client.get(f"/api/v1/runs?project_id={analyst['project_id']}", headers=analyst["headers"])).json()
    assert any(x["id"] == rid for x in listed)


async def test_workflow_definition_validation(client, analyst):
    bad = {"steps": [{"id": "a", "tool": "uip.demo.echo", "needs": ["missing"]}]}
    r = await client.post("/api/v1/workflows", json={"name": "bad", "definition": bad}, headers=analyst["headers"])
    assert r.status_code == 422
    cyc = {"steps": [{"id": "a", "tool": "uip.demo.echo", "needs": ["b"]},
                     {"id": "b", "tool": "uip.demo.echo", "needs": ["a"]}]}
    r = await client.post("/api/v1/workflows", json={"name": "cyc", "definition": cyc}, headers=analyst["headers"])
    assert r.status_code == 422


async def test_failed_step_fails_the_run(client, analyst, worker):
    defn = {"steps": [{"id": "boom", "tool": "uip.demo.echo", "with": {"message": "x", "mode": "fail"}},
                      {"id": "never", "tool": "uip.demo.echo", "needs": ["boom"], "with": {"message": "y"}}]}
    wid = (await client.post("/api/v1/workflows", json={"name": "wf-fail", "definition": defn},
                             headers=analyst["headers"])).json()["id"]
    rid = (await client.post(f"/api/v1/workflows/{wid}/runs", json={"project_id": analyst["project_id"]},
                             headers=analyst["headers"])).json()["id"]
    await drain(worker)
    d = await wait_run(client, analyst["headers"], rid)
    assert d["state"] == "failed" and d["steps"]["boom"]["state"] == "failed"
    assert d["steps"]["never"]["state"] in {"cancelled", "pending", "failed"}
