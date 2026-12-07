"""
End-to-end: API -> PostgreSQL -> Redis Stream -> tool_worker -> registry -> CliAdapter -> PythonRuntime (netns)
-> uip.demo.echo -> ResultEnvelope -> raw_results + provenance + entities -> audit -> state -> API detail.
Also: failure with retries, timeout, cancel while running, cancel while queued.
"""
import asyncio

from sqlalchemy import text

from app.core.audit_logging import verify_chain
from tests.integration.conftest import detail, submit
from workers.scheduler_worker.main import tick
from workers.tool_worker.main import run_once


async def test_full_cycle(app, client, analyst, worker):
    t = await submit(client, analyst, message="alice_01", entity_type="username")
    assert await run_once(worker) == ["succeeded"]
    d = await detail(client, analyst, t["id"])
    task = d["task"]
    assert task["state"] == "succeeded" and task["started_at"] and task["finished_at"]
    assert task["result"]["status"] == "succeeded" and task["result"]["network_isolation"] == "netns"
    assert {"type": "text", "value": "alice_01", "file_ref": None} in task["result"]["artifacts"]
    [raw] = d["raw_results"]
    assert raw["exit_code"] == 0 and '"echo": "alice_01"' in raw["stdout"]
    [prov] = d["provenance"]
    assert prov["raw_result_id"] == raw["id"] and prov["tool_version"] == "1.0.0"
    assert task["result"]["provenance_id"] == prov["id"]
    assert d["entities"] == [{"id": d["entities"][0]["id"], "type": "username", "value": "alice_01"}]
    transitions = [(e["from"], e["to"]) for e in d["events"] if e["type"] == "task.state_changed"]
    assert transitions == [("pending", "queued"), ("queued", "running"), ("running", "succeeded")]
    assert "task.result_stored" in [e["type"] for e in d["events"]]
    async with app.state.sessionmaker() as s:
        assert (await verify_chain(s)) == (True, None)
        n = (await s.execute(text("select count(*) from audit_log where target = :t"), {"t": f"task:{t['id']}"})).scalar()
        assert n >= 2  # task.created + task.succeeded


async def test_entity_reuse_links_second_provenance(app, client, analyst, worker):
    for _ in range(2):
        await submit(client, analyst, message="shared_user", entity_type="username")
    assert await run_once(worker) == ["succeeded"]
    assert await run_once(worker) == ["succeeded"]
    async with app.state.sessionmaker() as s:
        links = (await s.execute(text("""select count(*) from entity_provenance ep join entities e on e.id = ep.entity_id
                                         where e.value = 'shared_user'"""))).scalar()
        revs = (await s.execute(text("""select count(*) from entity_revisions r join entities e on e.id = r.entity_id
                                        where e.value = 'shared_user'"""))).scalar()
    assert links == 2 and revs == 1


async def test_audit_tamper_detected(app, client, analyst, worker):
    await submit(client, analyst, message="x")
    async with app.state.sessionmaker() as s:
        row = (await s.execute(text("select id, payload from audit_log order by id desc limit 1"))).one()
        await s.execute(text("update audit_log set payload = '{\"forged\": true}' where id = :i"), {"i": row.id})
        await s.commit()
        ok, bad = await verify_chain(s)
        assert not ok and bad == row.id
        await s.execute(text("update audit_log set payload = cast(:p as jsonb) where id = :i"),
                        {"i": row.id, "p": __import__("json").dumps(row.payload)})
        await s.commit()
        assert (await verify_chain(s))[0]


async def test_failure_retries_then_fails(client, analyst, worker):
    t = await submit(client, analyst, message="x", mode="fail")
    assert await run_once(worker) == ["retrying"]
    await asyncio.sleep(0.7)
    assert (await tick(worker))["requeued_retries"] == 1
    assert await run_once(worker) == ["failed"]
    d = await detail(client, analyst, t["id"])
    assert d["task"]["attempt"] == 2 and d["task"]["error_code"] == "tool_exit_nonzero"
    assert "simulated failure" in d["task"]["error_message"]
    assert [r["exit_code"] for r in d["raw_results"]] == [3, 3]


async def test_timeout(client, analyst, worker):
    t = await submit(client, analyst, message="x", mode="sleep", seconds=10, _timeout=1)
    assert await run_once(worker) == ["retrying"]
    await asyncio.sleep(1.1)
    await tick(worker)
    assert await run_once(worker) == ["timed_out"]
    d = await detail(client, analyst, t["id"])
    assert d["task"]["error_code"] == "timeout" and d["raw_results"][0]["duration_ms"] < 3000


async def test_cancel_while_running(client, analyst, worker):
    t = await submit(client, analyst, message="x", mode="sleep", seconds=20)
    run = asyncio.create_task(run_once(worker))
    for _ in range(50):
        await asyncio.sleep(0.1)
        if (await detail(client, analyst, t["id"]))["task"]["state"] == "running":
            break
    r = await client.post(f"/api/v1/tasks/{t['id']}/cancel", headers=analyst["headers"])
    assert r.json() == {"result": "cancel_requested"}
    assert await asyncio.wait_for(run, 10) == ["cancelled"]
    assert (await detail(client, analyst, t["id"]))["task"]["state"] == "cancelled"


async def test_cancel_while_queued(client, analyst, worker):
    t = await submit(client, analyst, message="x")
    assert (await client.post(f"/api/v1/tasks/{t['id']}/cancel", headers=analyst["headers"])).json() == {"result": "cancelled"}
    assert await run_once(worker) == ["skipped_terminal"]
    assert (await client.post(f"/api/v1/tasks/{t['id']}/cancel", headers=analyst["headers"])).status_code == 409
