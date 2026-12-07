"""
Component: Authentication (core/authentication)
Status: IMPLEMENTED (phase 1): argon2id password hashing, opaque bearer session tokens (32 bytes urlsafe),
only sha256(token) stored, expiry + revocation, inactive users rejected. No default accounts exist: the first admin
is created with `python -m app.cli create-admin` using a password supplied at runtime.
Tests: tests/integration/test_api.py
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.storage.models import Session as DbSession
from app.storage.models import User

_ph = PasswordHasher()
_DUMMY = _ph.hash("timing-equalizer")


def hash_password(pw: str) -> str:
    if len(pw) < 12:
        raise ValueError("password must be at least 12 characters")
    return _ph.hash(pw)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def login(session: AsyncSession, email: str, password: str, ttl_hours: int) -> str | None:
    user = (await session.execute(select(User).where(User.email == email.lower()))).scalar_one_or_none()
    try:
        _ph.verify(user.password_hash if user else _DUMMY, password)
    except VerifyMismatchError:
        return None
    if not user or not user.is_active:
        return None
    token = secrets.token_urlsafe(32)
    session.add(DbSession(user_id=user.id, token_hash=_token_hash(token),
                          expires_at=datetime.now(timezone.utc) + timedelta(hours=ttl_hours)))
    return token


async def logout(session: AsyncSession, token: str) -> None:
    row = (await session.execute(select(DbSession).where(DbSession.token_hash == _token_hash(token)))).scalar_one_or_none()
    if row:
        row.revoked_at = datetime.now(timezone.utc)


def bearer(request: Request) -> str:
    h = request.headers.get("authorization", "")
    if not h.lower().startswith("bearer "):
        raise HTTPException(401, "missing bearer token")
    return h[7:].strip()


async def get_db(request: Request):
    async with request.app.state.sessionmaker() as s:
        yield s


async def current_user(token: str = Depends(bearer), db: AsyncSession = Depends(get_db)) -> User:
    now = datetime.now(timezone.utc)
    row = (await db.execute(select(User).join(DbSession, DbSession.user_id == User.id).where(
        DbSession.token_hash == _token_hash(token), DbSession.revoked_at.is_(None), DbSession.expires_at > now,
        User.is_active.is_(True)))).scalar_one_or_none()
    if row is None:
        raise HTTPException(401, "invalid or expired session")
    return row
