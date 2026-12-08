"""Structural test: every source file starts with a descriptive header (docstring/comment). Every JSON file has a .md sidecar."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
SKIP = {"node_modules", "collection", "_store", "licenses", "projects", "dist", ".pytest_cache", "__pycache__", "data",
        "runs"}  # machine-generated data: per-run import records, documented in sources/runs/README.md


def files(ext):
    return [p for p in ROOT.rglob(f"*{ext}") if not SKIP & set(p.relative_to(ROOT).parts)]


def test_python_headers():
    bad = [str(p) for p in files(".py") if not p.read_text().lstrip().startswith('"""')]
    assert not bad, bad


def test_ts_headers():
    bad = [str(p) for p in files(".tsx") + files(".ts") if not p.read_text().lstrip().startswith("/**")]
    assert not bad, bad


def test_json_sidecars():
    bad = [str(p) for p in files(".json") if not pathlib.Path(str(p) + ".md").exists()]
    assert not bad, bad
