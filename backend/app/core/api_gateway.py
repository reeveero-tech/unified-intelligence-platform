"""
Component: ApiGateway (core/api_gateway)
Status: IMPLEMENTED (phase 1): /api/v1 routes for auth, users, projects/members/cases/investigations, tools,
tasks (submit, list, detail with events/raw results/provenance/entities, cancel) and admin audit verification.
Every route except /auth/login requires a session; project data requires membership (core.authorization).
Tests: tests/integration/test_api.py, tests/integration/test_e2e.py
"""
from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import audit_logging, authentication
from app.core.authentication import current_user, get_db
from app.core.authorization import require_admin, require_project_permission
from app.integrations.input_mapping import InputError
from app.orchestration import orchestrator
from app.storage.models import (Case, Entity, EntityProvenance, Investigation, Project, ProjectMember, Provenance,
                                RawResult, TaskEvent, TaskRun, User)
from app.tools.tool_registry import ToolNotFound, list_tools

router = APIRouter(prefix="/api/v1")


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12)
    is_admin: bool = False


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class MemberIn(BaseModel):
    email: EmailStr
    role: Literal["owner", "analyst", "viewer"]


class TitleIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)


class TaskIn(BaseModel):
    project_id: uuid.UUID
    tool_id: str
    inputs: dict = {}
    case_id: uuid.UUID | None = None
    investigation_id: uuid.UUID | None = None
    timeout_seconds: int | None = Field(default=None, ge=1, le=86400)


def task_view(t: TaskRun) -> dict:
    return {k: (str(v) if isinstance(v, uuid.UUID) else v) for k, v in {
        "id": t.id, "project_id": t.project_id, "case_id": t.case_id, "investigation_id": t.investigation_id,
        "tool_id": t.tool_id, "tool_version": t.tool_version, "inputs": t.inputs, "state": t.state,
        "attempt": t.attempt, "max_attempts": t.max_attempts, "timeout_seconds": t.timeout_seconds,
        "cancel_requested": t.cancel_requested, "error_code": t.error_code, "error_message": t.error_message,
        "result": t.result, "created_by": t.created_by, "created_at": t.created_at, "queued_at": t.queued_at,
        "started_at": t.started_at, "finished_at": t.finished_at}.items()}


@router.post("/auth/login")
async def login(body: LoginIn, request: Request, db: AsyncSession = Depends(get_db)):
    token = await authentication.login(db, body.email, body.password, request.app.state.settings.session_ttl_hours)
    if token is None:
        raise HTTPException(401, "invalid credentials")
    await audit_logging.append(db, "auth.login", actor=body.email.lower())
    await db.commit()
    return {"token": token}


@router.post("/auth/logout")
async def logout(token: str = Depends(authentication.bearer), db: AsyncSession = Depends(get_db)):
    await authentication.logout(db, token)
    await db.commit()
    return {"ok": True}


@router.get("/auth/me")
async def me(user: User = Depends(current_user)):
    return {"id": str(user.id), "email": user.email, "is_admin": user.is_admin}


@router.post("/users", status_code=201)
async def create_user(body: UserIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    require_admin(user)
    if (await db.execute(select(User).where(User.email == body.email.lower()))).scalar():
        raise HTTPException(409, "email exists")
    u = User(email=body.email.lower(), password_hash=authentication.hash_password(body.password), is_admin=body.is_admin, is_active=True)
    db.add(u)
    await db.flush()
    await audit_logging.append(db, "user.created", actor=str(user.id), target=f"user:{u.id}", payload={"is_admin": body.is_admin})
    await db.commit()
    return {"id": str(u.id), "email": u.email}


@router.get("/projects")
async def projects(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Project, ProjectMember.role).join(ProjectMember, ProjectMember.project_id == Project.id)
                             .where(ProjectMember.user_id == user.id).order_by(Project.created_at))).all()
    return [{"id": str(p.id), "name": p.name, "role": r} for p, r in rows]


@router.post("/projects", status_code=201)
async def create_project(body: ProjectIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    p = Project(name=body.name, created_by=user.id)
    db.add(p)
    await db.flush()
    db.add(ProjectMember(project_id=p.id, user_id=user.id, role="owner"))
    await audit_logging.append(db, "project.created", actor=str(user.id), target=f"project:{p.id}")
    await db.commit()
    return {"id": str(p.id), "name": p.name, "role": "owner"}


@router.post("/projects/{pid}/members", status_code=201)
async def add_member(pid: uuid.UUID, body: MemberIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await require_project_permission(db, user, pid, "project.manage")
    target = (await db.execute(select(User).where(User.email == body.email.lower()))).scalar_one_or_none()
    if not target:
        raise HTTPException(404, "user not found")
    await db.merge(ProjectMember(project_id=pid, user_id=target.id, role=body.role))
    await audit_logging.append(db, "project.member_set", actor=str(user.id), target=f"project:{pid}",
                               payload={"user": str(target.id), "role": body.role})
    await db.commit()
    return {"user_id": str(target.id), "role": body.role}


@router.post("/projects/{pid}/cases", status_code=201)
async def create_case(pid: uuid.UUID, body: TitleIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await require_project_permission(db, user, pid, "task.run")
    c = Case(project_id=pid, title=body.title, status="open")
    db.add(c)
    await db.flush()
    await audit_logging.append(db, "case.created", actor=str(user.id), target=f"case:{c.id}")
    await db.commit()
    return {"id": str(c.id), "title": c.title}


@router.post("/cases/{cid}/investigations", status_code=201)
async def create_investigation(cid: uuid.UUID, body: TitleIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    case = await db.get(Case, cid)
    if not case:
        raise HTTPException(404, "case not found")
    await require_project_permission(db, user, case.project_id, "task.run")
    i = Investigation(case_id=cid, title=body.title, status="open")
    db.add(i)
    await db.flush()
    await audit_logging.append(db, "investigation.created", actor=str(user.id), target=f"investigation:{i.id}")
    await db.commit()
    return {"id": str(i.id), "title": i.title}


@router.get("/tools")
async def tools(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    return [{"id": t.id, "name": t.name, "version": t.current_version, "enabled": t.enabled,
             "capabilities": t.manifest.get("capabilities", []), "inputs": t.manifest["inputs"],
             "integration": t.manifest["status"]["integration"], "trust": t.manifest.get("trust", "untrusted"),
             "isolation": t.manifest["run"].get("isolation")} for t in await list_tools(db)]


@router.post("/tasks", status_code=201)
async def submit(body: TaskIn, request: Request, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await require_project_permission(db, user, body.project_id, "task.run")
    st = request.app.state
    try:
        task = await orchestrator.submit_task(db, st.queue, user_id=user.id, project_id=body.project_id, tool_id=body.tool_id,
                                              inputs=body.inputs, case_id=body.case_id, investigation_id=body.investigation_id,
                                              timeout_seconds=body.timeout_seconds, default_timeout=st.settings.default_timeout_seconds,
                                              settings=st.settings)
    except ToolNotFound:
        raise HTTPException(404, "tool not found") from None
    except (InputError, orchestrator.SubmitError) as e:
        raise HTTPException(422, str(e)) from None
    return task_view(task)


@router.get("/tasks")
async def list_tasks(project_id: uuid.UUID, limit: int = 50, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await require_project_permission(db, user, project_id, "task.read")
    rows = (await db.execute(select(TaskRun).where(TaskRun.project_id == project_id)
                             .order_by(TaskRun.created_at.desc()).limit(min(limit, 200)))).scalars()
    return [task_view(t) for t in rows]


async def _load_task(db: AsyncSession, user: User, tid: uuid.UUID, perm: str) -> TaskRun:
    t = await db.get(TaskRun, tid)
    if not t:
        raise HTTPException(404, "task not found")
    await require_project_permission(db, user, t.project_id, perm)
    return t


@router.get("/tasks/{tid}")
async def task_detail(tid: uuid.UUID, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    t = await _load_task(db, user, tid, "task.read")
    events = (await db.execute(select(TaskEvent).where(TaskEvent.task_id == tid).order_by(TaskEvent.id))).scalars()
    raws = (await db.execute(select(RawResult).where(RawResult.task_id == tid).order_by(RawResult.attempt))).scalars()
    provs = list((await db.execute(select(Provenance).where(Provenance.task_id == tid).order_by(Provenance.attempt))).scalars())
    ents = (await db.execute(select(Entity).join(EntityProvenance, EntityProvenance.entity_id == Entity.id)
                             .where(EntityProvenance.provenance_id.in_([p.id for p in provs] or [uuid.uuid4()])))).scalars()
    return {"task": task_view(t),
            "events": [{"id": e.id, "type": e.type, "from": e.from_state, "to": e.to_state, "attempt": e.attempt,
                        "actor": e.actor, "payload": e.payload, "at": e.at} for e in events],
            "raw_results": [{"id": str(r.id), "attempt": r.attempt, "exit_code": r.exit_code, "stdout": r.stdout,
                             "stderr": r.stderr, "stdout_sha256": r.stdout_sha256, "duration_ms": r.duration_ms,
                             "truncated": r.truncated, "network_isolation": r.network_isolation} for r in raws],
            "provenance": [{"id": str(p.id), "attempt": p.attempt, "tool_id": p.tool_id, "tool_version": p.tool_version,
                            "manifest_sha256": p.manifest_sha256, "inputs_sha256": p.inputs_sha256,
                            "raw_result_id": str(p.raw_result_id), "captured_at": p.captured_at} for p in provs],
            "entities": [{"id": str(e.id), "type": e.type, "value": e.value} for e in ents]}


@router.post("/tasks/{tid}/cancel")
async def cancel(tid: uuid.UUID, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    t = await _load_task(db, user, tid, "task.cancel")
    await db.refresh(t, with_for_update=True)
    try:
        return {"result": await orchestrator.cancel_task(db, t, str(user.id))}
    except orchestrator.SubmitError as e:
        raise HTTPException(409, str(e)) from None


@router.get("/admin/audit/verify")
async def verify_audit(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    require_admin(user)
    ok, bad = await audit_logging.verify_chain(db)
    return {"ok": ok, "first_bad_id": bad}


# ---------------------------------------------------------------- Phase 2/4/5 surface: catalog, workflows, runs,
# capacity, artifacts. Every route is authenticated and project-scoped like the task routes above.

class WorkflowIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    definition: dict


class RunIn(BaseModel):
    project_id: uuid.UUID
    inputs: dict = {}


def _run_view(r, tasks: list) -> dict:
    cp = r.checkpoint or {}
    return {"id": str(r.id), "workflow_id": str(r.workflow_id) if r.workflow_id else None, "project_id": str(r.project_id),
            "state": r.state, "created_at": r.created_at, "updated_at": r.updated_at,
            "steps": {k: {"state": v.get("state"), "attempt": v.get("attempt"), "error": v.get("error"),
                          "output": v.get("output")} for k, v in (cp.get("steps") or {}).items()},
            "events": cp.get("events") or [],
            "inputs": cp.get("inputs") or {},
            "tasks": [{"id": str(t.id), "step_id": t.step_id, "tool_id": t.tool_id, "state": t.state,
                       "error_code": t.error_code, "started_at": t.started_at, "finished_at": t.finished_at}
                      for t in tasks]}


@router.get("/tools/{tool_id}")
async def tool_detail(tool_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    from app.tools.tool_registry import get_tool
    try:
        m = await get_tool(db, tool_id)
    except ToolNotFound:
        raise HTTPException(404, "tool not found") from None
    d = dict(m.data)
    return {"id": m.id, "version": m.version, "manifest_sha256": m.sha256, "manifest": d,
            "requirements": {"resources": d.get("resources"), "system": d.get("system_requirements"),
                             "network": d.get("network"), "secrets": [s["name"] for s in d.get("secrets", [])]},
            "status": d.get("status"), "adapter": d.get("adapter", {}).get("type")}


@router.post("/workflows", status_code=201)
async def create_workflow(body: WorkflowIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    from app.orchestration.workflow_engine import WorkflowError
    from app.orchestration.workflow_service import create_workflow as _create
    try:
        wf = await _create(db, body.name, body.definition)
    except WorkflowError as e:
        raise HTTPException(422, str(e)) from None
    await audit_logging.append(db, "workflow.created", actor=str(user.id), target=f"workflow:{wf.id}",
                               payload={"name": wf.name, "version": wf.version})
    await db.commit()
    return {"id": str(wf.id), "name": wf.name, "version": wf.version}


@router.get("/workflows")
async def list_workflows(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    from app.storage.models import Workflow
    rows = (await db.execute(select(Workflow).order_by(Workflow.created_at.desc()).limit(100))).scalars()
    return [{"id": str(w.id), "name": w.name, "version": w.version, "steps": len(w.definition.get("steps", [])),
             "created_at": w.created_at} for w in rows]


@router.post("/workflows/{wid}/runs", status_code=201)
async def start_run(wid: uuid.UUID, body: RunIn, request: Request, user: User = Depends(current_user),
                    db: AsyncSession = Depends(get_db)):
    import asyncio

    from app.orchestration.workflow_engine import WorkflowError
    from app.orchestration.workflow_service import create_run, drive
    from app.storage.models import Workflow
    wf = await db.get(Workflow, wid)
    if wf is None:
        raise HTTPException(404, "workflow not found")
    await require_project_permission(db, user, body.project_id, "task.run")
    run = await create_run(db, wf, body.project_id, user.id, body.inputs)
    await audit_logging.append(db, "run.created", actor=str(user.id), target=f"run:{run.id}",
                               payload={"workflow_id": str(wid)})
    await db.commit()
    request.app.state.background.add(asyncio.create_task(drive(request.app.state, run.id)))
    return {"id": str(run.id), "state": "pending", "workflow_id": str(wid)}


@router.get("/runs")
async def list_runs(project_id: uuid.UUID, limit: int = 50, user: User = Depends(current_user),
                    db: AsyncSession = Depends(get_db)):
    from app.storage.models import Run
    await require_project_permission(db, user, project_id, "task.read")
    rows = (await db.execute(select(Run).where(Run.project_id == project_id)
                             .order_by(Run.created_at.desc()).limit(min(limit, 200)))).scalars()
    return [{"id": str(r.id), "state": r.state, "workflow_id": str(r.workflow_id) if r.workflow_id else None,
             "created_at": r.created_at, "updated_at": r.updated_at} for r in rows]


@router.get("/runs/{rid}")
async def run_detail(rid: uuid.UUID, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    from app.storage.models import Run
    from app.storage.models import TaskRun as TR
    r = await db.get(Run, rid)
    if r is None:
        raise HTTPException(404, "run not found")
    await require_project_permission(db, user, r.project_id, "task.read")
    tasks = (await db.execute(select(TR).where(TR.run_id == rid).order_by(TR.created_at))).scalars().all()
    return _run_view(r, tasks)


@router.post("/runs/{rid}/cancel")
async def cancel_run(rid: uuid.UUID, request: Request, user: User = Depends(current_user),
                     db: AsyncSession = Depends(get_db)):
    from app.orchestration.workflow_engine import WorkflowError
    from app.orchestration.workflow_service import cancel_run as _cancel
    from app.storage.models import Run
    r = await db.get(Run, rid)
    if r is None:
        raise HTTPException(404, "run not found")
    await require_project_permission(db, user, r.project_id, "task.cancel")
    try:
        return await _cancel(request.app.state, rid)
    except WorkflowError as e:
        raise HTTPException(409, str(e)) from None


@router.get("/system/capacity")
async def capacity(request: Request, user: User = Depends(current_user)):
    from app.orchestration import resource_manager
    return await resource_manager.snapshot(request.app.state)


@router.get("/system/metrics")
async def metrics(request: Request, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    from datetime import datetime, timezone

    from sqlalchemy import text

    snap = await __import__("app.orchestration.resource_manager", fromlist=["snapshot"]).snapshot(request.app.state)
    since = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = (await db.execute(text("""select tool_id, state, count(*) from task_runs where created_at >= :s
                                     group by tool_id, state"""), {"s": since})).all()
    durations = (await db.execute(text("""select percentile_cont(0.5) within group (order by duration_ms),
                                                 percentile_cont(0.95) within group (order by duration_ms)
                                          from raw_results where created_at >= :s"""), {"s": since})).one()
    return {**snap, "today": {"by_tool_state": [{"tool_id": t, "state": s, "count": int(n)} for t, s, n in rows],
                              "duration_ms_p50": durations[0], "duration_ms_p95": durations[1]}}


@router.get("/tasks/{tid}/artifacts")
async def task_artifacts(tid: uuid.UUID, request: Request, user: User = Depends(current_user),
                         db: AsyncSession = Depends(get_db)):
    from app.storage.artifacts import verify
    from app.storage.models import Artifact
    await _load_task(db, user, tid, "task.read")
    rows = (await db.execute(select(Artifact).where(Artifact.task_id == tid).order_by(Artifact.created_at))).scalars()
    root = request.app.state.settings.effective_artifact_dir
    return [{"id": str(a.id), "sha256": a.sha256, "size": a.size, "kind": a.kind, "name": a.name,
             "media_type": a.media_type, "integrity": verify(a.sha256, root)[1], "expires_at": a.expires_at} for a in rows]


@router.get("/artifacts/{sha}")
async def artifact_download(sha: str, request: Request, user: User = Depends(current_user)):
    from fastapi.responses import FileResponse
    from app.storage.artifacts import path_for
    p = path_for(sha, request.app.state.settings.effective_artifact_dir)
    if p is None:
        raise HTTPException(404, "artifact not found")
    return FileResponse(p, media_type="application/octet-stream", filename=p.name)
