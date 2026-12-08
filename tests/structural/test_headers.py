"""Structural test: every tracked source file starts with a descriptive header (docstring/comment). Every tracked JSON file has a .md sidecar.

Scope is the git-tracked tree (`git ls-files`), not the working directory: a virtualenv, node_modules or a downloaded
source mirror must never be able to fail or pass the repository's own structural rules.
Sidecar exemption: `sources/registry/projects/*.json` are per-source generated data records (600+ files) documented
collectively by sources/registry/projects/README.md; requiring 600 stub sidecars would be noise, not documentation.
Status: IMPLEMENTED (phase 3).
"""
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
SIDECAR_EXEMPT_PREFIX = "sources/registry/projects/"


def tracked(suffix: str) -> list[pathlib.Path]:
    out = subprocess.run(["git", "ls-files", f"*{suffix}"], cwd=ROOT, capture_output=True, text=True, check=True)
    return [ROOT / line for line in out.stdout.splitlines() if line.strip()]


def test_python_headers():
    bad = [str(p.relative_to(ROOT)) for p in tracked(".py") if not p.read_text().lstrip().startswith('"""')]
    assert not bad, bad


def test_ts_headers():
    bad = [str(p.relative_to(ROOT)) for p in tracked(".tsx") + tracked(".ts")
           if not p.read_text().lstrip().startswith("/**")]
    assert not bad, bad


def test_json_sidecars():
    bad = [str(p.relative_to(ROOT)) for p in tracked(".json")
           if SIDECAR_EXEMPT_PREFIX not in str(p.relative_to(ROOT))
           and not pathlib.Path(str(p) + ".md").exists()]
    assert not bad, bad
