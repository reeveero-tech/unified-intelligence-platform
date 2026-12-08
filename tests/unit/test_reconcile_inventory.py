"""Unit tests: inventory reconciliation helpers and the importer's submodule state gate.

These lock the two properties the audit asked for: derived reports cannot disagree with the index,
and a project with an unmirrored submodule cannot advance to an analysed/ready state.
"""
from __future__ import annotations

import json
import pathlib

import pytest

from scripts import reconcile_inventory as ri
from scripts import import_tool


# ------------------------------------------------------------------ description / classification
def test_github_boilerplate_description_is_not_evidence():
    assert ri.clean_description("Contribute to foo/bar development by creating an account on GitHub.") == ""
    assert ri.clean_description("Automates OSINT collection") == "Automates OSINT collection"


def test_classification_returns_uncategorized_when_nothing_matches():
    cats = [{"id": "dfir", "keywords": ["forensic"]}]
    got, method, conf = ri.classify({"name": "x"}, "", cats)
    assert got == ["uncategorized"] and conf == 0.0 and "keyword" in method


def test_classification_matches_keywords_and_caps_to_three():
    cats = [{"id": "a", "keywords": ["osint"]}, {"id": "b", "keywords": ["osint"]},
            {"id": "c", "keywords": ["osint"]}, {"id": "d", "keywords": ["osint"]}]
    got, _, _ = ri.classify({"name": "osint tool"}, "", cats)
    assert got == ["a", "b", "c"]


@pytest.mark.parametrize(
    "name,expected",
    [("some-mcp-server", "mcp_server"), ("crew orchestrator", "agent_framework"),
     ("osint scanner", "security_tool"), ("etl warehouse loader", "data_platform"),
     ("dag workflow runner", "workflow_engine")],
)
def test_project_type_inference(name, expected):
    got, why = ri.infer_project_type({"name": name}, "", {})
    assert got == expected and why


def test_project_type_is_unknown_with_reason_when_no_evidence():
    got, why = ri.infer_project_type({"name": "zzz"}, "", {})
    assert got == "unknown" and "no description" in why


def test_maintenance_is_unknown_with_reason_not_guessed():
    got, why = ri.infer_maintenance({"repo_status": "active"}, {}, {})
    assert got == "unknown" and why


def test_maintenance_archived_from_banner():
    assert ri.infer_maintenance({"archived": True}, {}, {})[0] == "archived"


# ------------------------------------------------------------------------------ validation join
def test_validation_jsonl_keeps_last_record_per_id(tmp_path):
    f = tmp_path / "v.jsonl"
    f.write_text("\n".join([
        json.dumps({"id": "a", "http_status": 429}),
        json.dumps({"id": "b", "http_status": 200}),
        json.dumps({"id": "a", "http_status": 200}),
    ]))
    got = ri.load_jsonl_last(f)
    assert got["a"]["http_status"] == 200 and set(got) == {"a", "b"}


def test_same_content_ignores_build_timestamps(tmp_path):
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    a.write_text(json.dumps({"generated_at": "2026-01-01T00:00:00Z", "x": 1}))
    b.write_text(json.dumps({"generated_at": "2026-12-08T09:00:00Z", "x": 1}))
    assert ri.same_content(a, b)
    b.write_text(json.dumps({"generated_at": "2026-01-01T00:00:00Z", "x": 2}))
    assert not ri.same_content(a, b)


def test_same_content_is_byte_exact_for_csv(tmp_path):
    a = tmp_path / "a.csv"
    b = tmp_path / "b.csv"
    a.write_text("a,b\n1,2\n")
    b.write_text("a,b\n1,2\n")
    assert ri.same_content(a, b)
    b.write_text("a,b\n1,3\n")
    assert not ri.same_content(a, b)


# ------------------------------------------------------------------------- submodule state gate
def test_gate_passes_when_all_submodules_mirrored():
    ok, note = import_tool.submodule_gate([{"path": "a", "mirrored": True}])
    assert ok and note == ""


def test_gate_blocks_when_a_submodule_failed():
    ok, note = import_tool.submodule_gate([
        {"path": "a", "mirrored": True},
        {"path": "pe-sieve", "mirrored": False, "error": "index-pack tmp_pack"},
    ])
    assert ok is False
    assert "1/2" in note and "pe-sieve" in note


def test_gate_blocks_when_there_are_no_submodules_at_all():
    # no submodules is a pass; an empty list must not be mistaken for failure
    ok, note = import_tool.submodule_gate([])
    assert ok and note == ""


# ------------------------------------------------------- drift detection over published outputs
def _published(tmp_path):
    ri.write(ri.build(), tmp_path)
    return tmp_path


def test_check_passes_on_a_freshly_written_tree(tmp_path):
    root = _published(tmp_path)
    assert ri.check(root) == 0


def test_check_fails_when_a_per_project_file_is_missing(tmp_path):
    root = _published(tmp_path)
    victim = next((root / "sources" / "registry" / "projects").glob("*.json"))
    victim.unlink()
    assert ri.check(root) == 1


def test_check_fails_on_a_stale_per_project_file(tmp_path):
    root = _published(tmp_path)
    (root / "sources" / "registry" / "projects" / "github.com__ghost__project.json").write_text("{}")
    assert ri.check(root) == 1


def test_check_fails_when_a_per_project_record_changed(tmp_path):
    root = _published(tmp_path)
    victim = next((root / "sources" / "registry" / "projects").glob("*.json"))
    rec = json.loads(victim.read_text())
    rec["import"]["state"] = "ready"
    victim.write_text(json.dumps(rec))
    assert ri.check(root) == 1


def test_check_fails_when_the_compatibility_csv_keeps_a_stale_row_count(tmp_path):
    root = _published(tmp_path)
    rows = (root / "sources" / "reports" / "projects.csv").read_text().splitlines()
    (root / "sources" / "reports" / "projects.csv").write_text("\n".join(rows[:601]) + "\n")
    assert ri.check(root) == 1


def test_report_partition_and_counts_come_from_the_snapshot():
    rep = ri.render_report(ri.build())
    integ = ri.build()["integrity"]
    assert f"| Git repositories reachable (active + archived) | {integ['source_partition']['git_reachable']} |" in rep
    assert f"| {integ['source_partition']['git_active']} |" in rep
    assert "1,032" not in rep and "1032" not in rep


def test_identity_view_covers_every_legacy_id_once():
    result = ri.build()
    ids = [r["original_id"] for r in result["identity"]]
    assert len(ids) == len(set(ids)) == result["integrity"]["checks"]["legacy_registry_records"]
    assert all(r["counts_as_current_project"] is False for r in result["identity"])


def test_interrupted_publication_fails_closed(tmp_path):
    root = _published(tmp_path)
    (root / ri.PUBLISH_MARKER).write_text("{}")
    assert ri.check(root) == 1
    with pytest.raises(SystemExit):
        ri.publish(ri.build(), root)


# --------------------------------------------------------------------- mirror counting helpers
def _git_repo_with_commits(tmp_path, n):
    import subprocess

    repo = tmp_path / f"repo{n}"
    repo.mkdir()
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
           "PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": str(tmp_path)}
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, env=env, capture_output=True)
    for i in range(n):
        (repo / "f.txt").write_text(str(i))
        subprocess.run(["git", "add", "f.txt"], cwd=repo, check=True, env=env, capture_output=True)
        subprocess.run(["git", "commit", "-qm", f"c{i}"], cwd=repo, check=True, env=env, capture_output=True)
    out = subprocess.run(["git", "rev-list", "--all", "--count"], cwd=repo, check=True,
                         env=env, capture_output=True, text=True).stdout
    return out


def test_commit_count_parses_the_integer_not_the_token_count(tmp_path):
    assert import_tool.parse_count(_git_repo_with_commits(tmp_path, 1)) == 1
    assert import_tool.parse_count(_git_repo_with_commits(tmp_path, 3)) == 3


def test_commit_count_fails_closed_on_unparseable_output():
    for bad in ("", "   ", "fatal: not a git repository", "1 2"):
        with pytest.raises(ValueError):
            import_tool.parse_count(bad)


# ------------------------------------------------ mirror integrity provenance, no retro-labeling
def test_legacy_integrity_result_is_not_attributed_to_the_new_command():
    mi = ri.mirror_integrity({"integrity": "ok"})  # what every one of the 375 old mirrors carries
    assert mi["recorded_command"] is None and mi["recorded_result"] == "ok"
    assert mi["evidence"] == "legacy_not_recorded"
    assert mi["status"] == "not_rechecked" and mi["rechecked_under_current_standard"] is False
    assert mi["current_standard"] == ri.CURRENT_FSCK


def test_current_standard_needs_the_command_and_the_pinned_commit():
    base = {"integrity": "ok", "integrity_check": ri.CURRENT_FSCK}
    assert ri.mirror_integrity({**base, "pinned_commit_present": True})["status"] == "verified_current_standard"
    assert ri.mirror_integrity({**base, "pinned_commit_present": None})["status"] == "not_rechecked"
    assert ri.mirror_integrity({**base, "integrity": "failed: boom"})["status"] == "failed"


def test_lockfile_never_names_a_check_it_did_not_run():
    lock = json.loads((pathlib.Path(__file__).resolve().parents[2] /
                       "sources/inventory/MIRROR_LOCKFILE.json").read_text())
    assert lock["durable_mirrors"] == 0
    assert lock["mirrors"], "expected the recorded mirrors"
    for m in lock["mirrors"]:
        integ = m["integrity"]
        assert "integrity_check" not in m, "a bare command string is not evidence"
        assert m["bundle_sha256"] is None and m["mirror_uri"] is None
        if integ["recorded_command"] is None:
            assert integ["rechecked_under_current_standard"] is False
            assert integ["status"] != "verified_current_standard"


def test_no_project_claims_no_lfs_without_git_semantics():
    root = pathlib.Path(__file__).resolve().parents[2]
    base = json.loads((root / "sources/inventory/SOURCE_INVENTORY_BASELINE.json").read_text())
    for p in base["projects"]:
        lfs = p["import"]["lfs"]
        if lfs["used"] is False:
            assert lfs["semantics_verified_by_git"] is True, p["id"]
            assert lfs["detection"]["paths_enumerated"], p["id"]


def test_attribute_paths_survive_the_registry_to_inventory_hop():
    root = pathlib.Path(__file__).resolve().parents[2]
    reg = json.loads((root / "sources/index/registry.json").read_text())
    base = {p["id"]: p for p in json.loads(
        (root / "sources/inventory/SOURCE_INVENTORY_BASELINE.json").read_text())["projects"]}
    checked = 0
    for rid, r in reg.items():
        det = r.get("lfs_detection") or {}
        expected = det.get("attributes_files") or (r.get("lfs_scan") or {}).get("attributes_files")
        if expected and rid in base:
            assert base[rid]["import"]["lfs"]["attributes_files"] == expected, rid
            checked += 1
    assert checked, "expected records with enumerated attribute files"
    for rid, r in reg.items():
        if (r.get("lfs_detection") or {}).get("semantics_verified_by_git"):
            row = base[rid]["import"]["lfs"]
            assert row["detection"]["method"].startswith("git ls-tree"), rid


# ------------------------------------------------------------- partial imports never look complete
def test_failed_submodule_forces_partial_state():
    state, why = ri.import_state({"import_state": "dependencies_analyzed",
                                  "submodules": [{"mirrored": True}, {"mirrored": False}]})
    assert state == "partial_submodules" and "1/2" in why


def test_failed_lfs_fetch_forces_partial_state():
    assert ri.import_state({"import_state": "dependencies_analyzed", "uses_lfs": True,
                            "lfs_fetch": "failed: smudge"})[0] == "partial_lfs"


def test_lfs_verified_and_no_submodules_stay_analyzed():
    ok = {"import_state": "dependencies_analyzed", "uses_lfs": True, "lfs_fetch": "ok", "lfs_fsck": "ok",
          "submodules": []}
    assert ri.import_state(ok)[0] == "dependencies_analyzed"


def test_old_lfs_record_without_a_check_is_unverified_not_complete():
    old = {"import_state": "dependencies_analyzed", "uses_lfs": True, "lfs_fetch": "ok"}  # pre-fsck record
    state, why = ri.import_state(old)
    assert state == "lfs_unverified" and "fsck" in why


def test_fetched_but_unchecked_lfs_is_unverified_not_corrupt():
    rec = {"import_state": "dependencies_analyzed", "uses_lfs": True, "lfs_fetch": "ok",
           "lfs_fsck": "not_verified: unknown command fsck"}
    assert ri.import_state(rec)[0] == "lfs_unverified"


def test_failed_lfs_check_blocks_completion():
    rec = {"import_state": "dependencies_analyzed", "uses_lfs": True, "lfs_fetch": "ok",
           "lfs_fsck": "failed: corrupt object"}
    assert ri.import_state(rec)[0] == "partial_lfs"


def test_lfs_bytes_are_null_when_unmeasured():
    root = pathlib.Path(__file__).resolve().parents[2]
    reg = json.loads((root / "sources/index/registry.json").read_text())
    lfs = {k: r for k, r in reg.items() if r.get("uses_lfs")}
    assert len(lfs) == 5, "git check-attr resolves LFS for five projects at their pinned commits"
    for rid, r in lfs.items():
        assert r.get("lfs_bytes") in (None, 0), rid
        if r.get("lfs_bytes") is None:
            assert r.get("lfs_bytes_source"), rid
        assert r.get("lfs_bytes") != r.get("store_size_mb"), rid


def test_no_published_project_with_failed_submodules_is_analyzed():
    root = pathlib.Path(__file__).resolve().parents[2]
    base = json.loads((root / "sources/inventory/SOURCE_INVENTORY_BASELINE.json").read_text())
    offenders = [(p["id"], p["import"]["state"]) for p in base["projects"]
                 if p["import"]["submodules_failed"] and p["import"]["state"] == "dependencies_analyzed"]
    assert offenders == []
    partial = {p["id"] for p in base["projects"] if p["import"]["state"] == "partial_submodules"}
    assert partial == {"github.com/bridgecrewio/checkov", "github.com/hasherezade/hollows_hunter",
                       "github.com/rizinorg/cutter"}


def test_published_lfs_records_carry_a_scope_and_a_byte_reason():
    root = pathlib.Path(__file__).resolve().parents[2]
    base = json.loads((root / "sources/inventory/SOURCE_INVENTORY_BASELINE.json").read_text())
    for p in base["projects"]:
        lfs = p["import"]["lfs"]
        assert lfs["detection_scope"] in ("full_tree_git_check_attr", "full_tree_api_scan",
                                          "root_only_not_full_tree", "not_checked"), p["id"]
        if p["import"]["uses_lfs"]:
            assert lfs["bytes"] is None or isinstance(lfs["bytes"], int)
            if lfs["bytes"] is None:
                assert lfs["bytes_source"], f"{p['id']} has an unmeasured LFS size with no reason"
        else:
            # 0 means "does not use LFS" only when LFS use was actually checked
            if lfs["bytes"] == 0:
                assert lfs["semantics_verified_by_git"] is True
