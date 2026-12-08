"""
Restore test: restore a backup into a CLEAN database and prove the data is usable, not just present.

  scripts/restore.py --backup /path/backup-<ts> --target-db uip_restore_test [--json evidence.json]

Steps: drop/create the target database -> pg_restore -> compare row counts with the manifest -> re-verify every
artifact sha256 from the archive -> read the newest succeeded task with its raw result and provenance through SQL
(the same rows the API serves). Exit 0 only if all of it holds.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def plain(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def psql(dburl: str, sql: str) -> str:
    r = subprocess.run(["psql", dburl, "-At", "-F", "|", "-c", sql], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"psql failed: {r.stderr[-500:]}")
    return r.stdout.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backup", required=True)
    ap.add_argument("--target-db", default="uip_restore_test")
    ap.add_argument("--json")
    a = ap.parse_args()
    src = plain(os.environ["UIP_DATABASE_URL"])
    admin = src.rsplit("/", 1)[0] + "/postgres"
    target = src.rsplit("/", 1)[0] + "/" + a.target_db
    b = Path(a.backup)
    manifest = json.loads((b / "manifest.json").read_text())

    psql(admin, f'DROP DATABASE IF EXISTS "{a.target_db}" WITH (FORCE)')
    psql(admin, f'CREATE DATABASE "{a.target_db}"')
    r = subprocess.run(["pg_restore", "-d", target, "--no-owner", str(b / "db.dump")], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"pg_restore failed: {r.stderr[-600:]}")

    q = ("select 'tools', count(*) from tools union all select 'task_runs', count(*) from task_runs "
         "union all select 'raw_results', count(*) from raw_results union all select 'artifacts', count(*) from artifacts "
         "union all select 'runs', count(*) from runs union all select 'audit_log', count(*) from audit_log "
         "union all select 'entities', count(*) from entities union all select 'provenance', count(*) from provenance")
    restored = {line.split("|")[0]: int(line.split("|")[1]) for line in psql(target, q).splitlines() if line}
    counts_ok = all(restored.get(k) == v for k, v in manifest["row_counts"].items())

    work = b / "_restore_check"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    artifacts_ok = True
    bad = []
    if manifest.get("artifact_archive"):
        subprocess.run(["tar", "xzf", str(b / manifest["artifact_archive"]), "-C", str(work)], check=True)
        for f in manifest["artifacts"]["files"]:
            p = work / f["path"]
            if not p.exists() or sha256(p) != f["sha256"]:
                artifacts_ok = False
                bad.append(f["path"])

    task = psql(target, "select id, tool_id, state, error_code from task_runs where state='succeeded' "
                        "order by finished_at desc limit 1")
    readable = False
    detail = {}
    if task:
        tid, tool_id, state, _ = task.split("|")
        raw = psql(target, f"select exit_code, length(stdout), stdout_sha256 from raw_results where task_id='{tid}' "
                           "order by attempt desc limit 1")
        prov = psql(target, f"select tool_id, tool_version from provenance where task_id='{tid}' limit 1")
        readable = bool(raw) and bool(prov)
        detail = {"task_id": tid, "tool_id": tool_id, "raw_result": raw, "provenance": prov}

    evidence = {"backup": str(b), "target_db": a.target_db, "row_counts_manifest": manifest["row_counts"],
                "row_counts_restored": restored, "counts_match": counts_ok,
                "artifacts_verified": len(manifest["artifacts"]["files"]), "artifacts_ok": artifacts_ok,
                "bad_artifacts": bad, "data_readable_after_restore": readable, "sample": detail,
                "ok": counts_ok and artifacts_ok and readable}
    if a.json:
        Path(a.json).write_text(json.dumps(evidence, indent=1) + "\n")
    print(json.dumps(evidence, indent=1))
    return 0 if evidence["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
