"""Structural test: ARCHITECTURE_INDEX.json lists exactly the repository files (generated dirs excluded).

The test calls the generator's own `tracked()`, so a regression in the generator fails here; it does not
re-implement the logic and check its own copy.
"""
import json
import pathlib

from scripts.generate_file_map import tracked as generator_tracked

ROOT = pathlib.Path(__file__).resolve().parents[2]


def tracked():
    return set(generator_tracked())


def index_paths():
    return [e["path"] for e in json.loads((ROOT / "ARCHITECTURE_INDEX.json").read_text())["files"]]


def test_index_matches_tree():
    assert set(index_paths()) == tracked(), set(index_paths()) ^ tracked()


def test_index_has_no_git_admin_entries():
    """The index is a repository index, not a snapshot of one machine's .git directory."""
    assert [p for p in index_paths() if p == ".git" or p.startswith(".git/")] == []


def test_generator_ignores_untracked_build_artifacts():
    """A local `pip install -e` leaves *.egg-info in the tree; the generator must not pick it up."""
    stray = ROOT / "backend" / "zz_stray_artifact.tmp"
    stray.write_text("x")
    try:
        assert "backend/zz_stray_artifact.tmp" not in tracked()
        assert set(index_paths()) == tracked()
    finally:
        stray.unlink()


def test_generator_change_is_caught_by_this_test(monkeypatch):
    """If the generator stops excluding a skipped tree, the comparison above must fail — prove it here."""
    import scripts.generate_file_map as gen

    monkeypatch.setattr(gen, "SKIP", {".git"})
    assert set(gen.tracked()) != set(index_paths())  # e.g. sources/registry/projects/* would be indexed
