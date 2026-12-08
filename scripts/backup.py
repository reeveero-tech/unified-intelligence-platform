"""
Backup: PostgreSQL dump + artifact store + a manifest with counts and sha256s.

  scripts/backup.py --out /path/backup-<ts>
  scripts/backup.py --verify /path/backup-<ts>       # re-hash and compare with the manifest

Reads UIP_DATABASE_URL (plain postgres://... or postgresql+asyncpg://...). Artifacts come from
UIP_ARTIFACT_DIR (default data/artifacts). Nothing is written outside --out.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def plain_url(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://").replace("postgresql+psycopg://", "postgresql://")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def counts(url: str) -> dict:
    q = ("select 'tools', count(*) from tools union all select 'task_runs', count(*) from task_runs "
         "union all select 'raw_results', count(*) from raw_results union all select 'artifacts', count(*) from artifacts "
         "union all select 'runs', count(*) from runs union all select 'audit_log', count(*) from audit_log "
         "union all select 'entities', count(*) from entities union all select 'provenance', count(*) from provenance")
    out = subprocess.run(["psql", url, "-At", "-F", "|", "-c", q], capture_output=True, text=True)
    if out.returncode:
        raise SystemExit(f"counts failed: {out.stderr[-400:]}")
    return {line.split("|")[0]: int(line.split("|")[1]) for line in out.stdout.strip().splitlines() if line}


def do_backup(out: Path) -> int:
    url = plain_url(os.environ["UIP_DATABASE_URL"])
    art = Path(os.environ.get("UIP_ARTIFACT_DIR", ROOT / "data" / "artifacts"))
    out.mkdir(parents=True, exist_ok=True)
    dump = out / "db.dump"
    r = subprocess.run(["pg_dump", url, "-Fc", "-f", str(dump)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"pg_dump failed: {r.stderr[-500:]}")
    art_files = []
    if art.exists():
        tar = out / "artifacts.tar.gz"
        subprocess.run(["tar", "czf", str(tar), "-C", str(art), "."], check=True) if any(art.iterdir()) else None
        for p in sorted(art.rglob("*")):
            if p.is_file():
                art_files.append({"path": p.relative_to(art).as_posix(), "sha256": sha256(p), "size": p.stat().st_size})
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "database_url_host": url.split("@")[-1], "db_dump_sha256": sha256(dump), "db_dump_bytes": dump.stat().st_size,
        "row_counts": counts(url), "artifacts": {"files": art_files, "count": len(art_files),
                                                  "bytes": sum(f["size"] for f in art_files)},
        "artifact_archive": "artifacts.tar.gz" if art_files else None,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(json.dumps({"backup": str(out), "db_sha256": manifest["db_dump_sha256"], "rows": manifest["row_counts"],
                      "artifacts": manifest["artifacts"]["count"]}, indent=1))
    return 0


def do_verify(path: Path) -> int:
    m = json.loads((path / "manifest.json").read_text())
    dump = path / "db.dump"
    ok = sha256(dump) == m["db_dump_sha256"]
    bad = [f for f in m["artifacts"]["files"] if sha256(path / "artifacts.tar.gz") and False]
    if m.get("artifact_archive"):
        subprocess.run(["tar", "xzf", str(path / m["artifact_archive"]), "-C", str(path / "_restore_check")],
                       check=False) if (path / "_restore_check").mkdir(exist_ok=True) is None else None
        base = path / "_restore_check"
        bad = [f["path"] for f in m["artifacts"]["files"] if sha256(base / f["path"]) != f["sha256"]]
    print(json.dumps({"db_dump_matches": ok, "artifacts_checked": len(m["artifacts"]["files"]), "bad": bad}))
    return 0 if ok and not bad else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--verify")
    a = ap.parse_args()
    if a.verify:
        raise SystemExit(do_verify(Path(a.verify)))
    if not a.out:
        raise SystemExit("--out is required")
    raise SystemExit(do_backup(Path(a.out)))
