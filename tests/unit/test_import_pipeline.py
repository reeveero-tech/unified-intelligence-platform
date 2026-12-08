"""Unit tests: source index (canonicalisation, parsing, dedup) and source validation classification.

These cover the contract that matters for correctness of the registry:
a throttled forge (HTTP 403/429) is *never* recorded as an unavailable project, because downstream
import/report steps treat `unavailable` as "this project does not exist".
"""
from __future__ import annotations

import json

import pytest

from scripts import index_sources, validate_sources


# --------------------------------------------------------------------------- canonicalisation
@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://github.com/Owner/Repo", "github.com/owner/repo"),
        ("https://github.com/Owner/Repo.git", "github.com/owner/repo"),
        ("https://github.com/Owner/Repo/", "github.com/owner/repo"),
        ("http://www.github.com/Owner/Repo/tree/main/sub", "github.com/owner/repo"),
        ("https://codeberg.org/mikf/gallery-dl", "codeberg.org/mikf/gallery-dl"),
        ("https://gitlab.freedesktop.org/poppler/poppler", "gitlab.freedesktop.org/poppler/poppler"),
        ("https://gitlab.com/a/b/c", "gitlab.com/a/b/c"),
        ("https://maltego.com/", "maltego.com"),
    ],
)
def test_canonical_normalises_forge_urls(url, expected):
    assert index_sources.canonical(url)[0] == expected


def test_canonical_collapses_case_and_suffix_variants():
    a = index_sources.canonical("https://github.com/Sherlock-Project/Sherlock")[0]
    b = index_sources.canonical("https://github.com/sherlock-project/sherlock.git")[0]
    c = index_sources.canonical("http://www.github.com/sherlock-project/sherlock/tree/master")[0]
    assert a == b == c


# --------------------------------------------------------------------------- list parsing
def _write(tmp_path, name, body):
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


def test_parse_reads_numbered_items_and_bare_urls(tmp_path):
    p = _write(
        tmp_path,
        "l.md",
        "# title\n\n1. [Alpha](https://github.com/o/alpha)\n- [Beta](https://github.com/o/beta)\n"
        "https://github.com/o/gamma\n\n## section\n4. [Delta](https://github.com/o/delta)\n",
    )
    rows = index_sources.parse(p)
    # a bare-URL entry carries the URL as its display name, with no title to invent
    assert [r["name"] for r in rows] == ["Alpha", "Beta", "https://github.com/o/gamma", "Delta"]
    assert rows[0]["url"] == "https://github.com/o/alpha"


def test_index_dedups_across_lists_and_keeps_every_occurrence(tmp_path, monkeypatch):
    _write(tmp_path, "a.md", "1. [Sherlock](https://github.com/sherlock-project/sherlock)\n")
    _write(tmp_path, "b.md", "1. [Sherlock alt](https://github.com/sherlock-project/sherlock.git)\n2. [Maigret](https://github.com/soxoj/maigret)\n")
    monkeypatch.setattr(index_sources, "LISTS", tmp_path)
    monkeypatch.setattr(index_sources, "OUT", tmp_path / "out")
    summary = index_sources.build()
    assert summary["occurrences"] == 3
    assert summary["unique"] == 2
    assert summary["duplicate_keys"] == 1
    written = json.loads((tmp_path / "out" / "source_index.json").read_text())
    assert {r["id"] for r in written} == {"github.com/sherlock-project/sherlock", "github.com/soxoj/maigret"}


# --------------------------------------------------------------------------- validation classification
REC = {
    "id": "github.com/o/repo",
    "vcs": "git",
    "host": "github.com",
    "owner": "o",
    "repo": "repo",
    "canonical_url": "https://github.com/o/repo",
    "original_url": "https://github.com/o/repo",
}


def _patch(monkeypatch, status, body="", commit="abc123", branch="main", urls=None):
    urls = urls or {}

    def fake_http(url, method="GET", limit=400_000, attempts=3):
        for k, v in urls.items():
            if k in url:
                return (v, url, "") if not isinstance(v, tuple) else v
        return status, REC["canonical_url"], body

    monkeypatch.setattr(validate_sources, "http", fake_http)
    monkeypatch.setattr(validate_sources, "ls_remote", lambda url: (branch, commit, None))


def test_throttled_forge_is_rate_limited_not_unavailable(monkeypatch):
    _patch(monkeypatch, 429, commit=None)
    r = validate_sources.validate(dict(REC))
    assert r["http_status"] == 429
    assert r["rate_limited"] is True
    assert r["repo_status"] == "rate_limited"
    assert r["license_status"] == "deferred"
    assert r["repo_status"] != "unavailable"
    assert any("throttled" in i for i in r["issues"])


def test_forbidden_is_also_treated_as_throttled(monkeypatch):
    _patch(monkeypatch, 403, commit=None)
    r = validate_sources.validate(dict(REC))
    assert r["repo_status"] == "rate_limited"


def test_missing_repo_is_unavailable(monkeypatch):
    _patch(monkeypatch, 404, commit=None)
    r = validate_sources.validate(dict(REC))
    assert r["repo_status"] == "unavailable"
    assert r["license_status"] == "unknown"
    assert r["rate_limited"] is False


def test_reachable_repo_gets_head_commit_and_license(monkeypatch):
    _patch(
        monkeypatch,
        200,
        body="MIT License",
        commit="deadbeef",
        urls={"raw.githubusercontent.com": (200, "x", "Permission is hereby granted, free of charge\n")},
    )
    r = validate_sources.validate(dict(REC))
    assert r["repo_status"] == "active"
    assert r["head_commit"] == "deadbeef"
    assert r["license_status"] == "verified"
    assert r["license_spdx"] == ["MIT"]


def test_archived_banner_is_detected(monkeypatch):
    _patch(monkeypatch, 200, body="This repository has been archived by the owner")
    r = validate_sources.validate(dict(REC))
    assert r["archived"] is True
    assert r["repo_status"] == "archived"


def test_restricted_license_is_flagged(monkeypatch):
    _patch(
        monkeypatch,
        200,
        urls={"raw.githubusercontent.com": (200, "x", "Business Source License 1.1\n")},
    )
    r = validate_sources.validate(dict(REC))
    assert r["license_status"] == "restricted"


# --------------------------------------------------------------------------- retry behaviour
def test_http_retries_throttled_status_then_succeeds(monkeypatch):
    calls = {"n": 0}

    def flaky(url, method="GET", limit=400_000):
        calls["n"] += 1
        return (429, url, "") if calls["n"] < 3 else (200, url, "ok")

    monkeypatch.setattr(validate_sources, "_http_once", flaky)
    monkeypatch.setattr(validate_sources.time, "sleep", lambda s: None)
    st, _, body = validate_sources.http("https://github.com/o/repo")
    assert (st, body, calls["n"]) == (200, "ok", 3)


def test_http_gives_up_after_attempts(monkeypatch):
    calls = {"n": 0}

    def always(url, method="GET", limit=400_000):
        calls["n"] += 1
        return 429, url, ""

    monkeypatch.setattr(validate_sources, "_http_once", always)
    monkeypatch.setattr(validate_sources.time, "sleep", lambda s: None)
    st, _, _ = validate_sources.http("https://github.com/o/repo", attempts=3)
    assert st == 429
    assert calls["n"] == 3


# ------------------------------------------------------- submodule URLs: nothing is dropped silently
@pytest.mark.parametrize(
    "parent,raw,expected",
    [
        ("https://github.com/a/b", "git@github.com:c/SAST-Core.git", "https://github.com/c/SAST-Core"),
        ("https://github.com/a/b", "https://github.com/x/y.git", "https://github.com/x/y"),
        ("https://github.com/a/b", "ssh://git@example.com:2222/o/r.git", "https://example.com/o/r"),
        ("https://github.com/a/b", "../sib.git", "https://github.com/a/sib"),
        ("https://github.com/a/b", "./sub/dir.git", "https://github.com/a/b/sub/dir"),
        ("https://github.com/a/b", "/abs/path.git", "https://github.com/abs/path"),
    ],
)
def test_submodule_urls_normalise(parent, raw, expected):
    from scripts import import_tool

    assert import_tool.normalize_submodule_url(parent, raw) == (expected, None)


@pytest.mark.parametrize("raw", ["git://example.com/o/r.git", "file:///tmp/x", "not a url", ""])
def test_unsupported_submodule_urls_are_rejected_with_a_reason(raw):
    from scripts import import_tool

    url, why = import_tool.normalize_submodule_url("https://github.com/a/b", raw)
    assert url is None and why


def test_an_unresolved_submodule_blocks_the_gate():
    from scripts import import_tool

    subs = [{"path": "ok", "mirrored": True},
            {"path": "weird", "mirrored": False, "error": "unsupported url scheme hg://"}]
    ok, note = import_tool.submodule_gate(subs, declared=2)
    assert ok is False and "weird" in note


def test_gate_fails_when_fewer_submodules_were_evaluated_than_declared():
    from scripts import import_tool

    ok, note = import_tool.submodule_gate([], declared=2)
    assert ok is False and "2/2" in note


# ------------------------------------------------------------- LFS: a failed fetch blocks completion
def test_lfs_failure_returns_the_partial_state(monkeypatch):
    from scripts import import_tool

    rec = {"id": "x", "uses_lfs": True}
    monkeypatch.setattr(import_tool, "fetch_lfs", lambda r, repo: "failed")
    assert import_tool.lfs_gate(rec, None) == "partial_lfs"


def test_no_lfs_is_not_a_blocker(monkeypatch):
    from scripts import import_tool

    monkeypatch.setattr(import_tool, "fetch_lfs", lambda r, repo: pytest.fail("must not fetch"))
    assert import_tool.lfs_gate({"uses_lfs": False}, None) is None


def test_fetch_lfs_records_the_command_and_the_failure(monkeypatch, tmp_path):
    import subprocess as sp

    from scripts import import_tool

    def fake_run(argv, **kw):
        assert argv[:3] == ["git", "lfs", "fetch"]
        return sp.CompletedProcess(argv, 1, "", "smudge error")

    monkeypatch.setattr(import_tool.subprocess, "run", fake_run)
    rec = {"id": "x"}
    assert import_tool.fetch_lfs(rec, tmp_path) == "failed"
    assert rec["lfs_fetch_command"] == "git lfs fetch --all" and rec["lfs_fetch"].startswith("failed:")
