"""Structural test: ARCHITECTURE_INDEX.json lists exactly the git-tracked repository files.

Scope is `git ls-files`: the index describes the repository, so untracked runtime artefacts (virtualenvs, node_modules,
downloaded mirrors) are out of scope by construction and can never desynchronise it.
Status: IMPLEMENTED (phase 3 fix - previous scope scanned the working directory instead of the tracked tree).
"""
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]


def tracked() -> set[str]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
    return {line for line in out.stdout.splitlines() if line.strip()}


def test_index_matches_tree():
    idx = {e["path"] for e in json.loads((ROOT / "ARCHITECTURE_INDEX.json").read_text())["files"]}
    assert idx == tracked(), idx ^ tracked()
