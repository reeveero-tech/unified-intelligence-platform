"""Structural test: ARCHITECTURE_INDEX.json lists exactly the tracked repository files (generated dirs excluded)."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
SKIP = {"node_modules", "dist", ".pytest_cache", "__pycache__", "data", "_store", "licenses", "projects"}


def tracked():
    return {str(p.relative_to(ROOT)) for p in ROOT.rglob("*")
            if p.is_file() and not SKIP & set(p.relative_to(ROOT).parts) and p.name != ".env" and not p.name.endswith(".tsbuildinfo")}


def test_index_matches_tree():
    idx = {e["path"] for e in json.loads((ROOT / "ARCHITECTURE_INDEX.json").read_text())["files"]}
    assert idx == tracked(), idx ^ tracked()
