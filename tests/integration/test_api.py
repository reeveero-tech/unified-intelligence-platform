"""API: health/readiness, authentication, admin separation, RBAC, task create/retrieve, input validation."""
from tests.integration.conftest import login, make_user, submit


async def test_health_ready(client):
    assert (await client.get("/health")).json() == {"status": "ok"}
    r = await client.get("/ready")
    assert r.status_code == 200, r.text
    assert r.json()["checks"]["migrations"] == "ok"


async def test_auth(app, client):
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    email = await make_user(app)
    assert (await client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-password!!"})).status_code == 401
    h = await login(client, email)
    assert (await client.get("/api/v1/auth/me", headers=h)).json()["email"] == email
    await client.post("/api/v1/auth/logout", headers=h)
    assert (await client.get("/api/v1/auth/me", headers=h)).status_code == 401


async def test_admin_separation(app, client, analyst):
    admin_h = await login(client, await make_user(app, admin=True))
    assert (await client.post("/api/v1/users", json={"email": "new1@example.com", "password": "x" * 12}, headers=admin_h)).status_code == 201
    assert (await client.post("/api/v1/users", json={"email": "new2@example.com", "password": "x" * 12}, headers=analyst["headers"])).status_code == 403
    # admin has no implicit access to project data or tool execution
    r = await client.post("/api/v1/tasks", json={"project_id": analyst["project_id"], "tool_id": "uip.demo.echo", "inputs": {"message": "x"}}, headers=admin_h)
    assert r.status_code == 404
    assert (await client.get("/api/v1/admin/audit/verify", headers=admin_h)).json()["ok"] is True


async def test_rbac(app, client, analyst):
    viewer = await make_user(app)
    vh = await login(client, viewer)
    pid = analyst["project_id"]
    assert (await client.get(f"/api/v1/tasks?project_id={pid}", headers=vh)).status_code == 404
    await client.post(f"/api/v1/projects/{pid}/members", json={"email": viewer, "role": "viewer"}, headers=analyst["headers"])
    assert (await client.get(f"/api/v1/tasks?project_id={pid}", headers=vh)).status_code == 200
    r = await client.post("/api/v1/tasks", json={"project_id": pid, "tool_id": "uip.demo.echo", "inputs": {"message": "x"}}, headers=vh)
    assert r.status_code == 403
    assert (await client.post(f"/api/v1/projects/{pid}/members", json={"email": viewer, "role": "owner"}, headers=vh)).status_code == 403


async def test_task_create_and_retrieve(client, analyst):
    t = await submit(client, analyst, message="hello")
    assert t["state"] == "queued" and t["tool_version"] == "1.0.0" and t["attempt"] == 1
    lst = (await client.get(f"/api/v1/tasks?project_id={analyst['project_id']}", headers=analyst["headers"])).json()
    assert t["id"] in [x["id"] for x in lst]
    d = (await client.get(f"/api/v1/tasks/{t['id']}", headers=analyst["headers"])).json()
    assert [e["type"] for e in d["events"]] == ["task.created", "task.state_changed"]


async def test_task_validation(client, analyst):
    h, pid = analyst["headers"], analyst["project_id"]
    for inputs in ({}, {"message": "x", "mode": "evil"}, {"message": "x", "cmd": "id"}):
        assert (await client.post("/api/v1/tasks", json={"project_id": pid, "tool_id": "uip.demo.echo", "inputs": inputs}, headers=h)).status_code == 422
    assert (await client.post("/api/v1/tasks", json={"project_id": pid, "tool_id": "nope", "inputs": {}}, headers=h)).status_code == 404


async def test_case_must_belong_to_project(client, analyst):
    other = (await client.post("/api/v1/projects", json={"name": "other"}, headers=analyst["headers"])).json()["id"]
    case = (await client.post(f"/api/v1/projects/{other}/cases", json={"title": "c"}, headers=analyst["headers"])).json()["id"]
    r = await client.post("/api/v1/tasks", json={"project_id": analyst["project_id"], "tool_id": "uip.demo.echo",
                                                  "inputs": {"message": "x"}, "case_id": case}, headers=analyst["headers"])
    assert r.status_code == 422


async def test_ready_declares_control_plane_scope(client):
    body = (await client.get("/ready")).json()
    assert body["scope"] == "control_plane"
    assert body["checks"]["workers"]["required"] is False
    assert body["checks"]["consumer_group"] in ("ok", "missing")


async def test_ready_can_require_live_workers(client, app):
    app.state.settings.ready_require_workers = True
    key = "uip:workers:test-1"
    try:
        r = await client.get("/ready")
        assert r.status_code == 503, r.text
        assert r.json()["checks"]["workers"]["status"] == "missing"
        await app.state.queue.ensure_group()
        await app.state.redis.set(key, "alive", ex=15)
        r = await client.get("/ready")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["checks"]["workers"]["alive"] == ["test-1"]
        assert body["checks"]["workers"]["required"] is True
    finally:
        app.state.settings.ready_require_workers = False
        await app.state.redis.delete(key)
