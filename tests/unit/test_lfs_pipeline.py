"""LFS through the real process() path: detection scope, state reasons, and size measurement.

These run process() against a real local git repository (mirrored with `git clone --mirror`), with only the
`git lfs` commands faked, so the state, the review reason and the history note are the ones a real import writes.
"""
from __future__ import annotations

import os
import pathlib
import subprocess

import pytest

from scripts import import_tool


def _git(args, cwd, env=None):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True,
                          env={**os.environ, **(env or {})})


def _source_repo(tmp_path, files: dict[str, str]) -> tuple[str, str]:
    src = tmp_path / "src"
    src.mkdir()
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
    _git(["init", "-q"], src, env)
    for name, body in files.items():
        f = src / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body)
        _git(["add", name], src, env)
    _git(["commit", "-qm", "c"], src, env)
    sha = _git(["rev-parse", "HEAD"], src).stdout.strip()
    return str(src), sha


def _run_process(monkeypatch, tmp_path, files, fetch=(0, ""), fsck=(0, ""), lfs_objects=0):
    src, sha = _source_repo(tmp_path, files)
    root = tmp_path / "root"
    (root / "collection").mkdir(parents=True)
    monkeypatch.setattr(import_tool, "ROOT", root)
    monkeypatch.setattr(import_tool, "STORE", root / "collection" / "_store")
    monkeypatch.setattr(import_tool, "LIC", root / "licenses")
    monkeypatch.setattr(import_tool, "LOG", root / "log.jsonl")
    monkeypatch.setattr(import_tool, "store_path",
                        lambda url: root / "collection" / "_store" / url.split("//")[-1].replace("/", "__"))

    def fake_mirror(url, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["git", "clone", "--mirror", src, str(dest)], capture_output=True, text=True)
        if r.returncode != 0:
            return r.stderr
        if lfs_objects:
            obj = dest / "lfs" / "objects" / "aa"
            obj.mkdir(parents=True)
            (obj / "blob").write_bytes(b"x" * lfs_objects)
        return None

    monkeypatch.setattr(import_tool, "mirror", fake_mirror)
    real_run = subprocess.run

    def fake_run(argv, *a, **kw):
        if list(argv[:3]) == ["git", "lfs", "fetch"]:
            return subprocess.CompletedProcess(argv, fetch[0], "", fetch[1])
        if list(argv[:3]) == ["git", "lfs", "fsck"]:
            return subprocess.CompletedProcess(argv, fsck[0], "", fsck[1])
        return real_run(argv, *a, **kw)

    monkeypatch.setattr(import_tool.subprocess, "run", fake_run)
    rec = {"id": "example.com/o/r", "name": "r", "import_state": "discovered", "disk_kb": 10}
    val = {"resolved_url": "https://example.com/o/r.git", "head_commit": sha, "default_branch": "main",
           "repo_status": "active", "license_status": "verified", "license_spdx": ["MIT"], "issues": []}
    import_tool.process(rec, val, max_mb=100)
    return rec


# ------------------------------------------ detection: Git's own answer, checked against Git itself
def _git_lfs_paths(repo: pathlib.Path, sha: str) -> list[str]:
    """The reference implementation from the directive: ls-tree | check-attr --source."""
    env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ATTR_NOSYSTEM": "1"}
    ls = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "-z", "--name-only", sha],
                        capture_output=True, env=env, check=True)
    out = subprocess.run(["git", "-C", str(repo), "check-attr", "-z", "--stdin", f"--source={sha}", "filter"],
                         input=ls.stdout, capture_output=True, env=env, check=True).stdout
    fields = out.split(b"\0")[:-1]
    return [fields[i].decode() for i in range(0, len(fields), 3)
            if fields[i + 1] == b"filter" and fields[i + 2] == b"lfs"]


def _detect(tmp_path, files):
    src, sha = _source_repo(tmp_path, files)
    used, info = import_tool.detect_lfs(pathlib.Path(src), sha)
    assert set(info["lfs_paths_sample"]) == set(_git_lfs_paths(pathlib.Path(src), sha))
    return used, info


def test_root_rule_is_lfs(tmp_path):
    used, info = _detect(tmp_path, {".gitattributes": "*.bin filter=lfs\n", "a.bin": "x"})
    assert used is True and info["semantics_verified_by_git"] is True


def test_nested_rule_is_lfs(tmp_path):
    used, info = _detect(tmp_path, {"subdir/.gitattributes": "*.bin filter=lfs\n", "subdir/a.bin": "x"})
    assert used is True and info["attributes_files"] == ["subdir/.gitattributes"]


def test_deeper_minus_filter_cancels_the_root_rule(tmp_path):
    used, info = _detect(tmp_path, {".gitattributes": "*.bin filter=lfs\n",
                                    "sub/.gitattributes": "*.bin -filter\n", "sub/a.bin": "x"})
    assert used is False and info["lfs_path_count"] == 0


def test_deeper_bang_filter_leaves_the_attribute_unspecified(tmp_path):
    used, info = _detect(tmp_path, {".gitattributes": "*.bin filter=lfs\n",
                                    "sub/.gitattributes": "*.bin !filter\n", "sub/a.bin": "x"})
    assert used is False and info["lfs_path_count"] == 0


def test_attribute_macro_is_resolved_by_git(tmp_path):
    used, info = _detect(tmp_path, {".gitattributes": "[attr]lfs filter=lfs\na.txt lfs\n", "a.txt": "x"})
    assert used is True and info["lfs_paths_sample"] == ["a.txt"]


def test_last_matching_rule_and_directory_precedence(tmp_path):
    used, info = _detect(tmp_path, {
        ".gitattributes": "*.dat filter=lfs\n!*.dat filter=lfs\nkeep.dat filter=lfs\n",
        "sub/.gitattributes": "keep.dat -filter\n",
        "keep.dat": "x", "drop.dat": "x", "sub/keep.dat": "x",
    })
    assert used is True
    # `!*.dat` is a negative pattern, not an unset: drop.dat still matches the root rule; the deeper -filter wins
    assert set(info["lfs_paths_sample"]) == {"keep.dat", "drop.dat"}


def test_globstar_and_paths_with_spaces(tmp_path):
    used, info = _detect(tmp_path, {".gitattributes": "**/*.bin filter=lfs\n", "a b/c d.bin": "x"})
    assert used is True and info["lfs_paths_sample"] == ["a b/c d.bin"]


def test_unlistable_tree_is_undetermined_not_false(tmp_path):
    used, info = import_tool.detect_lfs(tmp_path / "missing", "deadbeef")
    assert used is None and info["semantics_verified_by_git"] is False and info["error"]


def test_check_attr_failure_is_undetermined_not_false(tmp_path, monkeypatch):
    src, sha = _source_repo(tmp_path, {".gitattributes": "*.bin filter=lfs\n", "a.bin": "x"})
    real = subprocess.run

    def fake_run(argv, *a, **kw):
        if "check-attr" in argv:
            return subprocess.CompletedProcess(argv, 129, b"", b"error: unknown option `source'")
        return real(argv, *a, **kw)

    monkeypatch.setattr(import_tool.subprocess, "run", fake_run)
    used, info = import_tool.detect_lfs(pathlib.Path(src), sha)
    assert used is None and info["error"] and "check-attr" in info["error"]


def test_only_a_complete_clean_check_may_say_no_lfs(tmp_path):
    used, info = _detect(tmp_path, {".gitattributes": "*.txt text\n", "a.txt": "x"})
    assert used is False
    assert info["paths_enumerated"] == 2 and info["semantics_verified_by_git"] is True


# ------------------------------------------------------------- process(): state, reasons and notes
def test_process_completes_when_fetch_and_check_pass(monkeypatch, tmp_path):
    rec = _run_process(monkeypatch, tmp_path, {"sub/.gitattributes": "*.bin filter=lfs\n", "sub/a.bin": "x"},
                       lfs_objects=7)
    assert rec["import_state"] == "dependencies_analyzed"
    assert rec["uses_lfs"] is True and rec["lfs_detection_scope"] == "full_tree_git_check_attr"
    assert rec["lfs_detection"]["semantics_verified_by_git"] is True
    assert rec["lfs_integrity"] == "verified" and rec["lfs_bytes"] == 7
    assert not rec.get("review_reasons")
    assert "ecosystems=" in rec["history"][-1]["note"]


def test_process_reports_the_fetch_failure_it_hit(monkeypatch, tmp_path):
    rec = _run_process(monkeypatch, tmp_path, {".gitattributes": "*.bin filter=lfs\n", "a.bin": "x"},
                       fetch=(1, "smudge error"), lfs_objects=5)
    assert rec["import_state"] == "partial_lfs"
    assert rec["lfs_integrity"] == "fetch_failed"
    assert any(r.startswith("LFS fetch failed: smudge error") for r in rec["review_reasons"])
    assert rec["history"][-1]["note"].startswith("LFS fetch failed: smudge error")
    assert rec["lfs_bytes"] == 5  # size is measured even though the import stopped


def test_process_reports_the_integrity_failure_it_hit(monkeypatch, tmp_path):
    rec = _run_process(monkeypatch, tmp_path, {".gitattributes": "*.bin filter=lfs\n", "a.bin": "x"},
                       fsck=(1, "corrupt object deadbeef"), lfs_objects=5)
    assert rec["import_state"] == "partial_lfs" and rec["lfs_integrity"] == "check_failed"
    assert any(r.startswith("LFS integrity check failed:") for r in rec["review_reasons"])
    assert "integrity check failed" in rec["history"][-1]["note"]
    assert rec["lfs_bytes"] == 5


def test_process_reports_an_unavailable_check_as_unverified(monkeypatch, tmp_path):
    rec = _run_process(monkeypatch, tmp_path, {".gitattributes": "*.bin filter=lfs\n", "a.bin": "x"},
                       fsck=(2, "Error: unknown command fsck"), lfs_objects=5)
    assert rec["import_state"] == "lfs_unverified" and rec["lfs_integrity"] == "not_verified"
    assert any("not verified" in r for r in rec["review_reasons"])
    assert "fetch ok" in rec["history"][-1]["note"]
    assert rec["lfs_bytes"] == 5


def test_process_measures_bytes_or_says_why_it_could_not(monkeypatch, tmp_path):
    rec = _run_process(monkeypatch, tmp_path, {".gitattributes": "*.bin filter=lfs\n", "a.bin": "x"},
                       fsck=(2, "Error: unknown command fsck"), lfs_objects=0)
    assert rec["lfs_bytes"] is None
    assert rec["lfs_bytes_source"], "an unmeasured size must carry a reason"
    assert rec["store_size_mb"] is not None
