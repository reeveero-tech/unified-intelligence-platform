"""
Admin CLI (NEW in phase 1): `python -m app.cli <command>`
  gen-master-key                 print a fresh 32-byte urlsafe-base64 key (store it outside git)
  create-admin --email E         password read from UIP_BOOTSTRAP_PASSWORD or prompted; no default accounts
  sync-tools                     validate and register manifests/tools/*.json
  verify-audit                   recompute the audit hash chain
Tests: tests/integration/test_api.py uses the same functions.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import getpass
import os
import sys

from app.core import audit_logging
from app.core.authentication import hash_password
from app.core.config_manager import load_settings
from app.storage.database import make_engine, make_sessionmaker
from app.storage.models import User
from app.tools.tool_registry import sync_manifests


async def _with_session(fn):
    s = load_settings()
    engine = make_engine(s.sqlalchemy_url)
    try:
        async with make_sessionmaker(engine)() as db:
            out = await fn(db, s)
            await db.commit()
            return out
    finally:
        await engine.dispose()


def main() -> int:
    p = argparse.ArgumentParser(prog="uip")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("gen-master-key")
    ca = sub.add_parser("create-admin")
    ca.add_argument("--email", required=True)
    sub.add_parser("sync-tools")
    sub.add_parser("verify-audit")
    a = p.parse_args()
    if a.cmd == "gen-master-key":
        print(base64.urlsafe_b64encode(os.urandom(32)).decode())
        return 0
    if a.cmd == "create-admin":
        pw = os.environ.get("UIP_BOOTSTRAP_PASSWORD") or getpass.getpass("admin password: ")

        async def f(db, s):
            u = User(email=a.email.lower(), password_hash=hash_password(pw), is_admin=True, is_active=True)
            db.add(u)
            await db.flush()
            await audit_logging.append(db, "user.created", actor="cli", target=f"user:{u.id}", payload={"is_admin": True})
            return str(u.id)
        print(asyncio.run(_with_session(f)))
        return 0
    if a.cmd == "sync-tools":
        print(asyncio.run(_with_session(lambda db, s: sync_manifests(db, s.manifests_dir))))
        return 0
    ok, bad = asyncio.run(_with_session(lambda db, s: audit_logging.verify_chain(db)))
    print({"ok": ok, "first_bad_id": bad})
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
