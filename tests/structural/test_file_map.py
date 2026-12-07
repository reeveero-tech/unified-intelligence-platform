"""Structural test: every file listed in ARCHITECTURE_INDEX.json exists, and every repo file is listed."""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]

def test_index_matches_tree():
    idx = {e["path"] for e in json.loads((ROOT / "ARCHITECTURE_INDEX.json").read_text())["files"]}
    tree = {str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    assert idx == tree, (idx ^ tree)
