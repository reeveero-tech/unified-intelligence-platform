"""Structural test: ARCHITECTURE_INDEX.json lists exactly the tracked repository files (generated dirs excluded)."""
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
SKIP = {".git", "node_modules", "dist", ".pytest_cache", "__pycache__", "data", "_store", "licenses", "projects"}


def tracked():
    """Git's index, not the working tree: build artifacts (egg-info, caches) must never affect the map."""
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True)
        names = [str(pathlib.PurePosixPath(n)) for n in out.stdout.decode("utf-8", "replace").split("\0") if n]
        if not names:
            raise OSError("empty git index")
    except (OSError, subprocess.CalledProcessError):
        names = [str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file()]
    return {n for n in names
            if not SKIP & set(pathlib.PurePosixPath(n).parts)
            and pathlib.PurePosixPath(n).name != ".env"
            and not n.endswith(".tsbuildinfo")}


def test_index_matches_tree():
    idx = {e["path"] for e in json.loads((ROOT / "ARCHITECTURE_INDEX.json").read_text())["files"]}
    assert idx == tracked(), idx ^ tracked()


def test_index_has_no_git_admin_entries():
    """The index is a repository index, not a snapshot of one machine's .git directory."""
    idx = [e["path"] for e in json.loads((ROOT / "ARCHITECTURE_INDEX.json").read_text())["files"]]
    assert [p for p in idx if p == ".git" or p.startswith(".git/")] == []


def test_untracked_build_artifacts_never_enter_the_map():
    """A local `pip install -e` leaves *.egg-info in the tree; it must not change the index or break the test."""
    stray = ROOT / "backend" / "zz_stray_artifact.tmp"
    stray.write_text("x")
    try:
        assert "backend/zz_stray_artifact.tmp" not in tracked()
        idx = {e["path"] for e in json.loads((ROOT / "ARCHITECTURE_INDEX.json").read_text())["files"]}
        assert idx == tracked()
    finally:
        stray.unlink()
