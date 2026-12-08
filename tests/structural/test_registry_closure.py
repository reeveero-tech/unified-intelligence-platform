"""Every source has exactly one documented decision; the published closure is reproducible from its inputs."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLOSURE = ROOT / "sources" / "reports" / "REGISTRY_CLOSURE.json"


def test_every_source_has_one_decision_and_counts_partition():
    data = json.loads(CLOSURE.read_text())
    decisions = data["decisions"]
    ids = [d["id"] for d in decisions]
    assert len(ids) == len(set(ids)) == data["total_sources"]
    assert sum(data["counts"].values()) == data["total_sources"]
    assert set(data["counts"]) <= set(data["definitions"])
    for d in decisions:
        assert d["decision"] in data["definitions"], d
        assert d["reason"], f"{d['id']} has no documented reason"
        assert d["evidence"], f"{d['id']} has no evidence pointer"
    # old-path identity rows are reported separately and never inflate the total
    assert all(a["alias_id"] != a["canonical_id"] for a in data["aliases"])


def test_closure_is_up_to_date_with_its_inputs():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "registry_closure.py"), "--check"],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr
