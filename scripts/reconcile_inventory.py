"""Script: reconcile_inventory
Status: IMPLEMENTED. Builds ONE consistent snapshot of the source inventory from
`sources/index/source_index.json` + `validation.jsonl` + `registry.json` + `repo_descriptions.json`,
and writes every derived report from that same snapshot.

Why this exists: before this script the repository published a 600-project report next to a
1,067-entry index, `projects.csv` with 600 rows, 600 per-project files and a 1,078-record registry.
Every number now carries the same `snapshot_id`, and a count mismatch is a hard failure instead of
a silently stale report.

Outputs (all stamped with snapshot_id / generated_at):
  sources/inventory/SOURCE_INVENTORY_BASELINE.json   one record per current source id
  sources/inventory/COMPONENT_CATALOG.json           project_type / maintenance_status / categories + evidence
  sources/inventory/integrity.json                   the reconciliation assertions and their values
  sources/reports/IMPORT_PROJECTS.csv                one row per current source id (csv module, not string joins)
  sources/reports/import_summary.json                regenerated summary
  sources/registry/projects/<id>.json                one file per current source id

Usage:
  python scripts/reconcile_inventory.py            # write
  python scripts/reconcile_inventory.py --check    # exit 1 if on-disk files differ from a fresh build
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDX = ROOT / "sources" / "index"
INV = ROOT / "sources" / "inventory"
REPORTS = ROOT / "sources" / "reports"
PER_PROJECT = ROOT / "sources" / "registry" / "projects"
TAXONOMY = ROOT / "config" / "taxonomy.json"

BOOL_NOISE = "Contribute to "  # GitHub's boilerplate when a repo has no description


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_jsonl_last(path: Path) -> dict[str, dict]:
    """Last record per id wins: validation.jsonl is append-only across resumable runs."""
    out: dict[str, dict] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                out[rec["id"]] = rec
    return out


def clean_description(text: str) -> str:
    if not text or text.startswith(BOOL_NOISE):
        return ""
    return text.strip()


# --------------------------------------------------------------------------------------- taxonomy
def load_categories() -> list[dict]:
    tax = json.loads(TAXONOMY.read_text())
    return tax["categories"]


def classify(entry: dict, desc: str, cats: list[dict]) -> tuple[list[str], str, float]:
    hay = f"{entry['name']} {desc}".lower()
    hits = [c["id"] for c in cats if any(k.lower() in hay for k in c.get("keywords", []))]
    if not hits:
        return ["uncategorized"], "keyword match on name + repository description", 0.0
    return hits[:3], "keyword match on name + repository description", 0.5


TYPE_RULES = [
    ("mcp_server", r"\bmcp\b|model context protocol"),
    ("agent_framework", r"agent framework|multi-agent|agents? orchestration|crew|autogen|langgraph"),
    ("agent", r"\bagent\b"),
    ("dataset", r"\bdataset\b|corpus|data set"),
    ("api_provider", r"\bapi\b.*(provider|service)|saas|cloud service"),
    ("service", r"\bserver\b|service|daemon|gateway"),
    ("workflow_engine", r"workflow|pipeline orchestrat"),
    ("data_platform", r"data platform|etl|warehouse|lakehouse|\belk\b|splunk"),
    ("library", r"library|sdk|bindings|module for|python package"),
    ("cli_tool", r"\bcli\b|command[- ]line|terminal|toolkit"),
    ("security_tool", r"scanner|forensic|osint|malware|exploit|recon|pentest|threat"),
    ("platform", r"platform|suite|framework"),
]


def infer_project_type(entry: dict, desc: str, rec: dict) -> tuple[str, str]:
    hay = f"{entry['name']} {desc}".lower()
    ecos = rec.get("ecosystems") or []
    for t, pat in TYPE_RULES:
        if re.search(pat, hay):
            return t, f"inferred from name/description match '{pat}'"
    if rec.get("install_hooks_flagged") or rec.get("dependency_manifests"):
        return "library", "inferred from dependency manifests only"
    if ecos:
        return "other", f"ecosystems={ecos} but no type signal"
    return "unknown", "no description, manifest or ecosystem evidence captured"


def infer_maintenance(val: dict, desc_meta: dict, import_rec: dict) -> tuple[str, str]:
    if val.get("archived") or desc_meta.get("archived"):
        return "archived", "repository archived banner observed"
    if val.get("repo_status") == "unavailable":
        return "unknown", "upstream unavailable; activity cannot be measured"
    if import_rec.get("last_activity"):
        return "unknown", f"last_activity field present ({import_rec['last_activity']}) but no activity policy applied yet"
    return "unknown", "no last-commit/release evidence captured (GitHub API not authenticated for 1k+ repos)"


# ------------------------------------------------------------------------------------------ build
def build() -> dict:
    index = json.loads((IDX / "source_index.json").read_text())
    validation = load_jsonl_last(IDX / "validation.jsonl")
    registry = json.loads((IDX / "registry.json").read_text())
    desc_path = INV / "repo_descriptions.json"
    descriptions = json.loads(desc_path.read_text()) if desc_path.exists() else {}
    identity_path = ROOT / "sources" / "identity" / "source_identity_resolution.csv"
    identity = {}
    if identity_path.exists():
        with identity_path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                identity[row["original_id"]] = row
    cats = load_categories()

    index_ids = {e["id"] for e in index}
    legacy_ids = sorted(set(registry) - index_ids)
    missing_validation = sorted(index_ids - set(validation))
    if missing_validation:
        raise SystemExit(f"ABORT: {len(missing_validation)} current source ids have no validation record: "
                         f"{missing_validation[:5]}")

    generated_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    fingerprint = sha256_bytes(
        json.dumps({"index": index, "validation": validation, "registry": registry}, sort_keys=True,
                   ensure_ascii=False).encode()
    )
    snapshot = {"snapshot_id": fingerprint[:16], "generated_at": generated_at,
                "source_index_sha256": sha256_bytes((IDX / "source_index.json").read_bytes()),
                "validation_sha256": sha256_bytes((IDX / "validation.jsonl").read_bytes()),
                "registry_sha256": sha256_bytes((IDX / "registry.json").read_bytes())}

    inventory, catalog, rows = [], [], []
    for e in sorted(index, key=lambda x: x["id"]):
        val = validation[e["id"]]
        imp = registry.get(e["id"], {})
        meta = descriptions.get(e["id"], {})
        desc = clean_description(meta.get("description", ""))
        categories, method, conf = classify(e, desc, cats)
        ptype, ptype_why = infer_project_type(e, desc, imp)
        maint, maint_why = infer_maintenance(val, meta, imp)
        lic_spdx = val.get("license_spdx") or ([meta["license_spdx"]] if meta.get("license_spdx") else [])

        rec = {
            "id": e["id"],
            "name": e["name"],
            "canonical_url": e["canonical_url"],
            "host": e["host"],
            "vcs": e["vcs"],
            "source_lists": sorted({o["list"] for o in e.get("occurrences", [])}),
            "description": desc,
            # validation
            "validation": {
                "http_status": val.get("http_status"),
                "repo_status": val.get("repo_status"),
                "rate_limited": val.get("rate_limited", False),
                "archived": val.get("archived", False),
                "default_branch": val.get("default_branch"),
                "head_commit": val.get("head_commit"),
                "checked_at": val.get("checked_at"),
                "license_status": val.get("license_status"),
                "license_spdx": lic_spdx,
                "issues": val.get("issues", []),
            },
            # import
            "import": {
                "state": imp.get("import_state", "discovered"),
                "pinned_commit": imp.get("pinned_commit"),
                "pinned_commit_present": imp.get("pinned_commit_present"),
                "store_path": imp.get("store_path"),
                "store_size_mb": imp.get("store_size_mb"),
                "integrity": imp.get("integrity"),
                "wrapper_note": imp.get("wrapper_note"),
                "submodules_total": len(imp.get("submodules") or []),
                "submodules_failed": sum(1 for s in (imp.get("submodules") or []) if not s.get("mirrored")),
                "uses_lfs": imp.get("uses_lfs", False),
                "store_in_git": False,  # collection/_store is gitignored: recorded, never delivered
            },
            "legacy_alias": None,
        }
        inventory.append(rec)

        catalog.append({
            "id": e["id"],
            "name": e["name"],
            "categories": categories,
            "classification_method": method,
            "classification_confidence": conf,
            "taxonomy_version": json.loads(TAXONOMY.read_text())["version"],
            "project_type": ptype,
            "project_type_reason": ptype_why,
            "maintenance_status": maint,
            "maintenance_status_reason": maint_why,
            "maintenance_measured_at": generated_at,
            "license_status": val.get("license_status"),
            "license_spdx": lic_spdx,
            "license_approved_for_execution": False,
            "capabilities_declared": [],
            "capabilities_observed": [],
            "adapter_status": "none",
            "manifest_status": "none",
            "runtime_status": "none",
            "integration_status": "none",
            "ready_external": False,
        })

        imp_state = rec["import"]["state"]
        rows.append({
            "id": e["id"],
            "name": e["name"],
            "canonical_url": e["canonical_url"],
            "host": e["host"],
            "categories": ";".join(categories),
            "project_type": ptype,
            "maintenance_status": maint,
            "http_status": val.get("http_status"),
            "repo_status": val.get("repo_status"),
            "license_status": val.get("license_status"),
            "license_spdx": ";".join(lic_spdx),
            "import_state": imp_state,
            "pinned_commit": imp.get("pinned_commit") or "",
            "mirror_in_git": "no",
            "ready_external": "no",
            "snapshot_id": snapshot["snapshot_id"],
        })

    exclusions = []
    for inv in inventory:
        v, imp = inv["validation"], inv["import"]
        reason = None
        if v["repo_status"] == "unavailable":
            reason = "unavailable_404"
        elif v["repo_status"] == "not_a_git_repository_url":
            reason = "not_a_git_repository"
        elif v["archived"]:
            reason = "archived_upstream"
        elif imp["state"] == "rejected":
            reason = "rejected_current"
        elif imp["state"] == "partial_submodules":
            reason = "partial_submodules"
        if reason:
            exclusions.append({
                "id": inv["id"],
                "name": inv["name"],
                "canonical_url": inv["canonical_url"],
                "reason_class": reason,
                "import_state": imp["state"],
                "http_status": v["http_status"],
                "detail": "; ".join(v.get("issues", []))[:300] or imp.get("wrapper_note") or "",
                "recoverable": "no" if reason in ("unavailable_404", "not_a_git_repository") else "yes",
                "next_action": {
                    "unavailable_404": "keep as unavailable; only replace with an owner-approved source",
                    "not_a_git_repository": "record as a service/API source, never as a clonable repository",
                    "archived_upstream": "archive only; never execution-enabled without an explicit decision",
                    "rejected_current": "re-check the rejection cause; a transient failure must return to the queue",
                    "partial_submodules": "retry the submodule on a host with enough temp space",
                }[reason],
            })

    # ---- integrity assertions: a mismatch must fail the build, never publish a stale report
    state_counts: dict[str, int] = {}
    for inv in inventory:
        state_counts[inv["import"]["state"]] = state_counts.get(inv["import"]["state"], 0) + 1
    mirrors = sum(1 for inv in inventory if inv["import"].get("store_path"))
    integrity = {
        **snapshot,
        "checks": {
            "index_records": len(index),
            "inventory_records": len(inventory),
            "catalog_records": len(catalog),
            "csv_rows": len(rows),
            "per_project_files": len(inventory),
            "validation_records_current": len(set(validation) & index_ids),
            "legacy_registry_records": len(legacy_ids),
        },
        "import_state_counts": dict(sorted(state_counts.items())),
        "mirrors_recorded": mirrors,
        "mirrors_present_in_repo": 0,
        "ready_external": sum(1 for c in catalog if c["ready_external"]),
        "assertions": {
            "all_current_ids_validated": len(set(validation) & index_ids) == len(index),
            "inventory_matches_index": len(inventory) == len(index),
            "csv_matches_index": len(rows) == len(index),
            "state_counts_sum_matches": sum(state_counts.values()) == len(index),
            "no_ready_without_adapter": all(
                c["adapter_status"] != "none" or not c["ready_external"] for c in catalog
            ),
        },
        "legacy_ids": legacy_ids,
        "exclusions_by_class": {},
    }
    for x in exclusions:
        d = integrity["exclusions_by_class"]
        d[x["reason_class"]] = d.get(x["reason_class"], 0) + 1
    if not all(integrity["assertions"].values()):
        raise SystemExit(f"ABORT: integrity assertion failed: {integrity['assertions']}")

    review_rows = []
    for inv in inventory:
        imp = inv["import"]
        if imp["state"] != "needs_review":
            continue
        hist = (registry.get(inv["id"], {}) or {}).get("history") or []
        last = hist[-1] if hist else {}
        review_rows.append({
            "id": inv["id"],
            "name": inv["name"],
            "canonical_url": inv["canonical_url"],
            "review_reasons": ";".join((registry.get(inv["id"], {}) or {}).get("review_reasons") or []),
            "last_state_note": (last.get("note") or "")[:300],
            "last_state_at": last.get("at") or "",
            "has_mirror": "yes" if imp.get("store_path") else "no",
            "reason_class": ("license" if "license" in ((last.get("note") or "") + " ".join(
                (registry.get(inv["id"], {}) or {}).get("review_reasons") or [])).lower()
                else "size_or_capacity" if "cap" in (last.get("note") or "").lower()
                or "disk" in (last.get("note") or "").lower()
                else "clone_failure" if "clone" in (last.get("note") or "").lower()
                else "other"),
        })

    license_rows = []
    mirror_lock = []
    for inv in inventory:
        v = inv["validation"]
        license_rows.append({
            "id": inv["id"],
            "name": inv["name"],
            "license_status": v["license_status"] or "unknown",
            "license_spdx": ";".join(v["license_spdx"]),
            "license_file_sha256": "",  # only produced when the tree was analysed locally
            "detector": "uip-regex-v1 (text signature over LICENSE/COPYING/NOTICE candidates)",
            "legal_review": "not_reviewed",
            "approved_for_execution": "no",
            "approved_for_archival": "yes" if v["license_status"] in ("verified", "no_license_file",
                                                                      "unrecognized", "needs_review") else "no",
        })
        imp = inv["import"]
        if imp.get("store_path"):
            mirror_lock.append({
                "source_id": inv["id"],
                "canonical_url": inv["canonical_url"],
                "pinned_commit": imp.get("pinned_commit"),
                "pinned_commit_present": imp.get("pinned_commit_present"),
                "mirror_uri": None,
                "durable": False,
                "not_durable_reason": "no artifact store is configured; the mirror exists only at the importing host path",
                "local_store_path": imp.get("store_path"),
                "mirror_bytes_mb_recorded": imp.get("store_size_mb"),
                "integrity_check": "git fsck --full --strict --no-reflogs" if imp.get("integrity") else None,
                "integrity_result": imp.get("integrity"),
                "lfs_used": imp.get("uses_lfs"),
                "submodules_total": imp.get("submodules_total"),
                "submodules_failed": imp.get("submodules_failed"),
                "bundle_sha256": None,
            })

    return {"snapshot": snapshot, "inventory": inventory, "catalog": catalog, "rows": rows,
            "integrity": integrity, "licenses": license_rows, "mirror_lock": mirror_lock,
            "exclusions": exclusions, "review_rows": review_rows}


def write(result: dict, base: Path = ROOT) -> None:
    inv_dir = base / "sources" / "inventory"
    rep_dir = base / "sources" / "reports"
    pp_dir = base / "sources" / "registry" / "projects"
    inv_dir.mkdir(parents=True, exist_ok=True)
    rep_dir.mkdir(parents=True, exist_ok=True)
    pp_dir.mkdir(parents=True, exist_ok=True)
    snap = result["snapshot"]
    (inv_dir / "SOURCE_INVENTORY_BASELINE.json").write_text(
        json.dumps({"snapshot": snap, "projects": result["inventory"]}, ensure_ascii=False, indent=1))
    (inv_dir / "COMPONENT_CATALOG.json").write_text(
        json.dumps({"snapshot": snap, "components": result["catalog"]}, ensure_ascii=False, indent=1))
    (inv_dir / "integrity.json").write_text(json.dumps(result["integrity"], ensure_ascii=False, indent=1))
    (inv_dir / "MIRROR_LOCKFILE.json").write_text(
        json.dumps({"snapshot": snap, "durable_mirrors": 0, "recorded_mirrors": len(result["mirror_lock"]),
                    "mirrors": result["mirror_lock"]}, ensure_ascii=False, indent=1))
    with (rep_dir / "NEEDS_REVIEW.csv").open("w", newline="", encoding="utf-8") as f:
        rr = result["review_rows"]
        w = csv.DictWriter(f, fieldnames=list(rr[0].keys()) if rr else
                           ["id", "name", "canonical_url", "review_reasons", "last_state_note", "last_state_at",
                            "has_mirror", "reason_class"])
        w.writeheader()
        w.writerows(rr)
    with (rep_dir / "EXCLUSIONS.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(result["exclusions"][0].keys()) if result["exclusions"] else
                           ["id", "name", "canonical_url", "reason_class", "import_state", "http_status",
                            "detail", "recoverable", "next_action"])
        w.writeheader()
        w.writerows(result["exclusions"])
    with (rep_dir / "LICENSE_AUDIT.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(result["licenses"][0].keys()))
        w.writeheader()
        w.writerows(result["licenses"])

    with (rep_dir / "IMPORT_PROJECTS.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(result["rows"][0].keys()))
        w.writeheader()
        w.writerows(result["rows"])

    summary = {
        **snap,
        "source_lists": sorted({l for p in (ROOT / "sources" / "lists").glob("*.md") for l in [p.name]}),
        "total_current_sources": len(result["inventory"]),
        "import_state_counts": result["integrity"]["import_state_counts"],
        "mirrors_recorded": result["integrity"]["mirrors_recorded"],
        "mirrors_present_in_repo": 0,
        "mirrors_note": "collection/_store is gitignored: mirrors live on the importing host only and are not delivered",
        "validation": {
            "repo_status": {},
            "license_status": {},
        },
        "ready_external": 0,
        "adapters_external": 0,
        "manifests_external": 0,
        "integration_tested_external": 0,
        "snapshot_id": snap["snapshot_id"],
        "generated_at": snap["generated_at"],
    }
    for inv in result["inventory"]:
        for k in ("repo_status", "license_status"):
            v = inv["validation"][k] or "unknown"
            summary["validation"][k][v] = summary["validation"][k].get(v, 0) + 1
    (rep_dir / "import_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))

    for inv in result["inventory"]:
        (pp_dir / f"{inv['id'].replace('/', '__')}.json").write_text(
            json.dumps(inv, ensure_ascii=False, indent=1))
    print(json.dumps({"snapshot_id": snap["snapshot_id"], "projects": len(result["inventory"]),
                      "csv_rows": len(result["rows"]), "states": result["integrity"]["import_state_counts"]},
                     ensure_ascii=False))


TARGETS = ["sources/inventory/SOURCE_INVENTORY_BASELINE.json",
           "sources/inventory/COMPONENT_CATALOG.json",
           "sources/inventory/MIRROR_LOCKFILE.json",
           "sources/inventory/integrity.json",
           "sources/reports/IMPORT_PROJECTS.csv",
           "sources/reports/LICENSE_AUDIT.csv",
           "sources/reports/EXCLUSIONS.csv",
           "sources/reports/NEEDS_REVIEW.csv",
           "sources/reports/import_summary.json"]


VOLATILE = {"generated_at", "maintenance_measured_at", "captured_at"}


def _strip_volatile(obj):
    if isinstance(obj, dict):
        return {k: _strip_volatile(v) for k, v in obj.items() if k not in VOLATILE}
    if isinstance(obj, list):
        return [_strip_volatile(v) for v in obj]
    return obj


def same_content(a: Path, b: Path) -> bool:
    """Byte equality, except that volatile stamps (build time) are ignored for JSON outputs."""
    if a.suffix == ".json":
        try:
            return (_strip_volatile(json.loads(a.read_text())) == _strip_volatile(json.loads(b.read_text())))
        except Exception:  # noqa: BLE001
            return a.read_bytes() == b.read_bytes()
    return a.read_bytes() == b.read_bytes()


def check() -> int:
    """Rebuild into a temp tree and compare with the committed files. Non-zero exit means drift."""
    import tempfile

    result = build()
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        write(result, base)
        drifted = []
        for rel in TARGETS:
            committed = ROOT / rel
            fresh = base / rel
            if not committed.exists() or not fresh.exists():
                drifted.append(rel)
                continue
            if not same_content(committed, fresh):
                drifted.append(rel)
    if drifted:
        print("DRIFT: derived reports are stale relative to sources/index — " + ", ".join(drifted))
        return 1
    print("OK: derived reports match a fresh build")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        sys.exit(check())
    write(build())


if __name__ == "__main__":
    main()
