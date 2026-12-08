"""Admission control refuses work the platform cannot drain, and capacity reports real state."""
import uuid


async def test_project_quota_backpressure(client, analyst, app):
    from app.orchestration.orchestrator import SubmitError, submit_task
    app.state.settings.max_queued_per_project = 2
    for i in range(2):
        r = await client.post("/api/v1/tasks", json={"project_id": analyst["project_id"], "tool_id": "uip.demo.echo",
                                                     "inputs": {"message": f"q{i}"}}, headers=analyst["headers"])
        assert r.status_code == 201, r.text
    r = await client.post("/api/v1/tasks", json={"project_id": analyst["project_id"], "tool_id": "uip.demo.echo",
                                                 "inputs": {"message": "overflow"}}, headers=analyst["headers"])
    assert r.status_code == 422 and "quota_exceeded" in r.text


async def test_capacity_snapshot_reports_limits_and_alerts(client, analyst, app):
    snap = (await client.get("/api/v1/system/capacity", headers=analyst["headers"])).json()
    assert snap["limits"]["max_queued_per_project"] >= 1
    assert "alerts" in snap and isinstance(snap["tasks"], dict)
    assert snap["host"]["cpu_count"] >= 1
