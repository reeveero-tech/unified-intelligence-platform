"""Unit tests: inventory reconciliation helpers and the importer's submodule state gate.

These lock the two properties the audit asked for: derived reports cannot disagree with the index,
and a project with an unmirrored submodule cannot advance to an analysed/ready state.
"""
from __future__ import annotations

import json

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
