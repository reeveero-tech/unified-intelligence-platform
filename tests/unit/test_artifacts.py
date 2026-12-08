"""Artifact store: content addressing, integrity, media type, usage and retention (no database)."""
import time
from datetime import datetime, timedelta, timezone

from app.storage import artifacts


def test_put_is_content_addressed_and_deduplicated(tmp_path):
    a = artifacts.put_bytes(b"%PDF-1.7 hello", "sample.pdf", tmp_path)
    b = artifacts.put_bytes(b"%PDF-1.7 hello", "copy.pdf", tmp_path)
    assert a.sha256 == b.sha256 and a.path == b.path
    assert a.media_type == "application/pdf"
    assert artifacts.usage(tmp_path) == {"files": 1, "bytes": len(b"%PDF-1.7 hello"), "root": str(tmp_path)}


def test_verify_detects_tampering(tmp_path):
    ref = artifacts.put_bytes(b"evidence", "e.txt", tmp_path)
    assert artifacts.verify(ref.sha256, tmp_path) == (True, "ok")
    with open(ref.path, "r+b") as fh:
        fh.write(b"X")
    ok, reason = artifacts.verify(ref.sha256, tmp_path)
    assert not ok and reason == "sha256_mismatch"


def test_cleanup_removes_old_files_only(tmp_path):
    old = artifacts.put_bytes(b"old", "old.txt", tmp_path)
    new = artifacts.put_bytes(b"new", "new.txt", tmp_path)
    past = time.time() - 3600
    import os
    os.utime(old.path, (past, past))
    removed = artifacts.cleanup(datetime.now(timezone.utc) - timedelta(minutes=10), tmp_path)
    assert removed == 1
    assert artifacts.verify(old.sha256, tmp_path)[0] is False
    assert artifacts.verify(new.sha256, tmp_path)[0] is True
