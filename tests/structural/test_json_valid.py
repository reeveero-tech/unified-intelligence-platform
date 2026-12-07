"""Structural test: all JSON files parse."""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]

def test_json_parses():
    for p in ROOT.rglob("*.json"):
        if "node_modules" not in p.parts:
            json.loads(p.read_text())
