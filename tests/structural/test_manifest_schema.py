"""Structural test: manifest JSON schema required fields == contracts.manifest.REQUIRED_FIELDS."""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.contracts.manifest import REQUIRED_FIELDS

def test_required_parity():
    schema = json.loads((ROOT / "manifests/schema/tool-manifest.schema.json").read_text())
    assert sorted(schema["required"]) == sorted(REQUIRED_FIELDS)
