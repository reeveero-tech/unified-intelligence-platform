"""Structural test: all repository JSON files parse."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
SKIP = {"node_modules", "dist", ".pytest_cache"}


def test_json_parses():
    for p in ROOT.rglob("*.json"):
        if not SKIP & set(p.relative_to(ROOT).parts):
            json.loads(p.read_text())
