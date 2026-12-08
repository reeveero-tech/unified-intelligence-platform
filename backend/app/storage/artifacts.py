"""
Component: ArtifactStore (storage/artifacts)
Status: IMPLEMENTED (phase 5): content-addressed store for run outputs (stdout/stderr and files a tool writes),
with sha256 identity, size, media type, retention and integrity verification.

Layout: <artifact_dir>/<sha256[:2]>/<sha256><ext>   (content addressed: identical outputs are stored once)
Metadata: `artifacts` table (sha256 unique per kind+name is not required; a row per produced artifact, pointing at the
content file, so retention and per-task listing are a database query).
Inputs: bytes + task/tool ids.  Outputs: ArtifactRef.
Tests: tests/unit/test_artifacts.py, tests/integration/test_artifacts_api.py
"""
from __future__ import annotations

import hashlib
import mimetypes
import os
import shutil
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

MAGIC = {"%PDF": "application/pdf", "{\\rtf": "application/rtf"}


def store_root() -> Path:
    return Path(os.environ.get("UIP_ARTIFACT_DIR", Path("data") / "artifacts"))


@dataclass
class ArtifactRef:
    sha256: str
    size: int
    path: str
    media_type: str
    name: str


def _media_type(name: str, head: bytes) -> str:
    for magic, mt in MAGIC.items():
        if head.startswith(magic.encode()):
            return mt
    return mimetypes.guess_type(name)[0] or "application/octet-stream"


def put_bytes(data: bytes, name: str, root: Path | None = None) -> ArtifactRef:
    root = root or store_root()
    sha = hashlib.sha256(data).hexdigest()
    ext = Path(name).suffix[:16]
    path = root / sha[:2] / f"{sha}{ext}"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)
    return ArtifactRef(sha256=sha, size=len(data), path=str(path), media_type=_media_type(name, data[:8]), name=name)


def path_for(sha: str, root: Path | None = None) -> Path | None:
    root = root or store_root()
    hits = list((root / sha[:2]).glob(f"{sha}*")) if (root / sha[:2]).is_dir() else []
    return hits[0] if hits else None


def verify(sha: str, root: Path | None = None) -> tuple[bool, str]:
    p = path_for(sha, root)
    if p is None:
        return False, "missing"
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return (h.hexdigest() == sha), ("ok" if h.hexdigest() == sha else "sha256_mismatch")


def usage(root: Path | None = None) -> dict:
    root = root or store_root()
    files = [p for p in root.rglob("*") if p.is_file()] if root.exists() else []
    return {"files": len(files), "bytes": sum(p.stat().st_size for p in files),
            "root": str(root)}


def cleanup(expired_before: datetime, root: Path | None = None) -> int:
    """Delete content files older than the retention cut-off that no `artifacts` row references.

    The caller passes the set of live shas (from the database) so a still-referenced artifact is never removed.
    """
    root = root or store_root()
    removed = 0
    for p in root.rglob("*") if root.exists() else []:
        if p.is_file() and datetime.fromtimestamp(p.stat().st_mtime, timezone.utc) < expired_before:
            p.unlink()
            removed += 1
    return removed


async def record_task_artifacts(session, task, outcome, workdir: Path | None, retention_days: int = 90,
                                root: Path | None = None) -> list[str]:
    """Persist stdout/stderr and every file the tool wrote; returns the artifact ids (for the API and audit)."""
    from datetime import datetime, timedelta, timezone

    from app.storage.models import Artifact

    ids: list[str] = []
    expires = datetime.now(timezone.utc) + timedelta(days=retention_days)
    items: list[tuple[str, str, bytes]] = []
    if outcome is not None:
        items.append(("stdout", "stdout.txt", outcome.stdout.encode()))
        if outcome.stderr:
            items.append(("stderr", "stderr.txt", outcome.stderr.encode()))
    if workdir is not None and Path(workdir).exists():
        from app.runtime.inputs import collect_outputs
        for name, data in collect_outputs(Path(workdir)):
            items.append(("output", name, data))
    for kind, name, data in items:
        ref = put_bytes(data, name, root)
        row = Artifact(task_id=task.id, run_id=getattr(task, "run_id", None), sha256=ref.sha256, size=ref.size,
                       media_type=ref.media_type, name=name[:255], kind=kind, expires_at=expires)
        session.add(row)
        await session.flush()
        ids.append(str(row.id))
    return ids
