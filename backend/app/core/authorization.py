"""
Component: Authorization (core/authorization)
Status: IMPLEMENTED (phase 1): project-scoped RBAC.
Roles: owner {manage, run, read}, analyst {run, read}, viewer {read}. Platform admins (users.is_admin) manage users
and the tool registry but get NO implicit project access or tool-execution rights (separation of platform
administration from tool execution). Non-members get 404 (no project existence leak); insufficient role gets 403.
Tests: tests/integration/test_api.py::test_rbac
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.storage.models import ProjectMember, User

ROLE_PERMISSIONS = {
    "owner": {"project.read", "project.manage", "task.read", "task.run", "task.cancel"},
    "analyst": {"project.read", "task.read", "task.run", "task.cancel"},
    "viewer": {"project.read", "task.read"},
}


async def require_project_permission(db: AsyncSession, user: User, project_id: uuid.UUID, perm: str) -> str:
    role = (await db.execute(select(ProjectMember.role).where(ProjectMember.project_id == project_id,
                                                               ProjectMember.user_id == user.id))).scalar()
    if role is None:
        raise HTTPException(404, "project not found")
    if perm not in ROLE_PERMISSIONS[role]:
        raise HTTPException(403, f"role {role} lacks {perm}")
    return role


def require_admin(user: User) -> None:
    if not user.is_admin:
        raise HTTPException(403, "platform admin required")
