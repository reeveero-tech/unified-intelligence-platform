"""Artifacts are stored per task, listed with integrity and downloadable through the API."""
from workers.tool_worker.main import run_once


async def test_artifacts_are_listed_and_downloadable(client, analyst, worker):
    r = await client.post("/api/v1/tasks", json={"project_id": analyst["project_id"], "tool_id": "uip.demo.echo",
                                                 "inputs": {"message": "artifact-me"}}, headers=analyst["headers"])
    tid = r.json()["id"]
    await run_once(worker)
    arts = (await client.get(f"/api/v1/tasks/{tid}/artifacts", headers=analyst["headers"])).json()
    assert arts and arts[0]["kind"] == "stdout" and arts[0]["integrity"] == "ok"
    dl = await client.get(f"/api/v1/artifacts/{arts[0]['sha256']}", headers=analyst["headers"])
    assert dl.status_code == 200 and b"artifact-me" in dl.content
    assert len(dl.content) == arts[0]["size"]
    assert (await client.get("/api/v1/artifacts/" + "0" * 64, headers=analyst["headers"])).status_code == 404
