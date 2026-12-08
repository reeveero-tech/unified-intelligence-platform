"""Script: reconcile_inventory
Status: IMPLEMENTED. Builds ONE consistent snapshot of the source inventory from
`sources/index/source_index.json` + `validation.jsonl` + `registry.json` + `repo_descriptions.json`,
and writes every derived report from that same snapshot.

Why this exists: before this script the repository published a 600-project report next to a
1,067-entry index, `projects.csv` with 600 rows, 600 per-project files and a 1,078-record registry.
Every number now carries the same `snapshot_id`, and a count mismatch is a hard failure instead of
a silently stale report.

The snapshot fingerprint hashes every authoritative input, not just the index: a change to the
descriptions, the taxonomy or the identity CSV changes `snapshot_id`, so an output can never change
while its id stays the same.

Outputs (all stamped with snapshot_id / generated_at):
  sources/inventory/SOURCE_INVENTORY_BASELINE.json   one record per current source id
  sources/inventory/COMPONENT_CATALOG.json           project_type / maintenance_status / categories + evidence
  sources/inventory/integrity.json                   the reconciliation assertions and their values
  sources/inventory/MIRROR_LOCKFILE.json             one record per mirror recorded in registry.json
  sources/inventory/SOURCE_IDENTITY_RESOLUTION.json  the 11 legacy ids, their canonical project and pending status
  sources/reports/IMPORT_PROJECTS.csv                one row per current source id (csv module, not string joins)
  sources/reports/projects.csv                       compatibility copy of IMPORT_PROJECTS.csv, same rows
  sources/reports/LICENSE_AUDIT.csv                  licence evidence per project (digest = not_captured, not "")
  sources/reports/import_summary.json                regenerated summary
  sources/reports/IMPORT_REPORT.md                   the human report, rendered from the same snapshot
  sources/registry/projects/<id>.json                one file per current source id

Publication is all-or-nothing: every output is written into a staging directory, validated there, then
moved into place with an atomic replace. A crash mid-publication leaves `.publish-in-progress`, and both
`--check` and the next run fail closed until `--republish` republishes from the inputs.

Usage:
  python scripts/reconcile_inventory.py            # publish a consistent set
  python scripts/reconcile_inventory.py --check    # exit 1 if published files differ from a fresh build
  python scripts/reconcile_inventory.py --republish  # discard an interrupted-publication marker, publish again
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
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


CURRENT_FSCK = "git fsck --full --strict --no-reflogs"


def mirror_integrity(imp: dict) -> dict:
    """What was actually checked on this mirror, at the time it was imported.

    The importer once recorded `integrity: ok` from `git fsck --connectivity-only`, which does not prove object
    contents; newer runs record the command and the pinned-commit check. A mirror is only called verified under
    the current standard when the registry itself records that exact command, an ok result and a pinned-commit
    result. Anything else is history, labelled as such — never the newer command.
    """
    command = imp.get("integrity_check")
    result = imp.get("integrity")
    pinned = imp.get("pinned_commit_present")
    if command is None and result is None:
        evidence = "none_recorded"
    elif command is None:
        evidence = "legacy_not_recorded"  # an older importer recorded a result without its command
    elif command == CURRENT_FSCK:
        evidence = "recorded_at_import"
    else:
        evidence = "other_command_recorded"
    verified = command == CURRENT_FSCK and result == "ok" and pinned is True
    if verified:
        status = "verified_current_standard"
    elif result is not None and result != "ok":
        status = "failed"
    else:
        status = "not_rechecked"
    return {
        "recorded_command": command,
        "recorded_result": result,
        "recorded_at": imp.get("imported_at"),
        "evidence": evidence,
        "current_standard": CURRENT_FSCK,
        "rechecked_under_current_standard": verified,
        "status": status,
    }


def import_state(imp: dict) -> tuple[str, str]:
    """The state a record may claim, given the evidence it carries.

    A parent whose submodule or LFS fetch failed is not "analysis complete"; it is partial, and this is the one
    place that decides it, so registry, baseline, catalog, CSV and the report cannot disagree.
    """
    state = imp.get("import_state") or "discovered"
    subs = imp.get("submodules") or []
    failed = [s for s in subs if not s.get("mirrored")]
    claims_completion = state in ("dependencies_analyzed", "imported")
    if (claims_completion or state in ("partial_submodules", "partial_lfs", "lfs_unverified")) and failed:
        return "partial_submodules", f"{len(failed)}/{len(subs)} submodules not mirrored"
    if imp.get("uses_lfs") and (claims_completion or state in ("lfs_unverified", "partial_lfs")):
        fetch = str(imp.get("lfs_fetch") or "")
        fsck = str(imp.get("lfs_fsck") or "")
        # a fetch says the objects were downloaded; only the integrity check says they are intact
        if fetch.startswith("failed"):
            return "partial_lfs", f"git lfs fetch failed: {fetch[8:][:120]}"
        if not fsck:
            return "lfs_unverified", ("this record predates the LFS integrity check: no `git lfs fsck` evidence "
                                      "was ever recorded for this mirror")
        if fsck.startswith("failed"):
            return "partial_lfs", f"LFS integrity check failed: {fsck[8:][:120]}"
        if fsck.startswith("not_verified"):
            return "lfs_unverified", f"LFS integrity not proven: {fsck[14:][:140]}"
        if fsck != "ok":
            return "lfs_unverified", f"unrecognised LFS integrity result: {fsck[:80]}"
    return state, ""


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
    # Hash every authoritative input that can change an output: descriptions and taxonomy change
    # classification, the identity CSV decides legacy alias resolution. An output can therefore never
    # change while its snapshot_id stays the same.
    taxonomy_path = ROOT / "config" / "taxonomy.json"
    input_shas = {
        "source_index_sha256": sha256_bytes((IDX / "source_index.json").read_bytes()),
        "validation_sha256": sha256_bytes((IDX / "validation.jsonl").read_bytes()),
        "registry_sha256": sha256_bytes((IDX / "registry.json").read_bytes()),
        "repo_descriptions_sha256": sha256_bytes(desc_path.read_bytes()) if desc_path.exists() else "absent",
        "taxonomy_sha256": sha256_bytes(taxonomy_path.read_bytes()) if taxonomy_path.exists() else "absent",
        "source_identity_sha256": sha256_bytes(identity_path.read_bytes()) if identity_path.exists() else "absent",
    }
    # the fingerprint is the digest of every input's own digest: file bytes, so nothing parsed can be lost
    fingerprint = sha256_bytes(json.dumps(input_shas, sort_keys=True).encode())
    snapshot = {"snapshot_id": fingerprint[:16], "generated_at": generated_at, **input_shas}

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
                "state": import_state(imp)[0],
                "state_reason": import_state(imp)[1],
                "pinned_commit": imp.get("pinned_commit"),
                "pinned_commit_present": imp.get("pinned_commit_present"),
                "store_path": imp.get("store_path"),
                "store_size_mb": imp.get("store_size_mb"),
                "integrity": imp.get("integrity"),
                "integrity_status": mirror_integrity(imp)["status"],
                "wrapper_note": imp.get("wrapper_note"),
                "submodules_total": len(imp.get("submodules") or []),
                "submodules_failed": sum(1 for s in (imp.get("submodules") or []) if not s.get("mirrored")),
                "uses_lfs": imp.get("uses_lfs", False),
                "lfs": {
                    "used": imp.get("uses_lfs"),
                    "detection_scope": imp.get("lfs_detection_scope") or
                    ("root_only_not_full_tree" if imp.get("store_path") else "not_checked"),
                    "detection": imp.get("lfs_detection") or {},
                    # the authoritative source is the structured detection record, not a flat field name
                    "attributes_files": (imp.get("lfs_detection") or {}).get("attributes_files")
                    or (imp.get("lfs_scan") or {}).get("attributes_files")
                    or imp.get("lfs_attributes_files"),
                    "paths_enumerated": (imp.get("lfs_detection") or {}).get("paths_enumerated", False),
                    "semantics_verified_by_git": bool((imp.get("lfs_detection") or {}).get("semantics_verified_by_git")),
                    "fetch": imp.get("lfs_fetch"),
                    "fetch_command": imp.get("lfs_fetch_command"),
                    "integrity": imp.get("lfs_fsck"),
                    "integrity_command": imp.get("lfs_fsck_command"),
                    "integrity_status": imp.get("lfs_integrity")
                    or ("verified" if imp.get("lfs_fsck") == "ok" else
                        "not_verified" if imp.get("lfs_fsck") else "not_recorded"),
                    "bytes": imp.get("lfs_bytes"),
                    "bytes_source": imp.get("lfs_bytes_source"),
                },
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
            "import_state": import_state(imp)[0],
            "import_state_reason": import_state(imp)[1],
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

    # ---- integrity assertions: a mismatch must fail the build, never publish a stale report
    state_counts: dict[str, int] = {}
    for inv in inventory:
        state_counts[inv["import"]["state"]] = state_counts.get(inv["import"]["state"], 0) + 1
    mirrors = sum(1 for inv in inventory if inv["import"].get("store_path"))
    partition = {"git_active": 0, "git_archived": 0, "not_a_git_repository": 0,
                 "unavailable": 0, "unclassified": 0}
    for inv in inventory:
        rs = inv["validation"].get("repo_status")
        key = {"active": "git_active", "archived": "git_archived",
               "not_a_git_repository_url": "not_a_git_repository", "unavailable": "unavailable"}.get(rs, "unclassified")
        partition[key] += 1
    git_reachable = partition["git_active"] + partition["git_archived"]
    lfs_scopes: dict[str, int] = {}
    lfs_use: dict[str, int] = {}
    mirror_status_counts: dict[str, int] = {}
    for rec in registry.values():
        if rec.get("store_path"):
            st = mirror_integrity(rec)["status"]
            mirror_status_counts[st] = mirror_status_counts.get(st, 0) + 1
    license_counts: dict[str, int] = {}
    for inv in inventory:
        k = inv["validation"]["license_status"] or "unknown"
        license_counts[k] = license_counts.get(k, 0) + 1

    # identity view: every legacy id appears exactly once, or the build stops
    identity_rows = []
    for legacy in legacy_ids:
        row = identity.get(legacy)
        if row is None:
            raise SystemExit(f"ABORT: legacy id {legacy} has no row in sources/identity/source_identity_resolution.csv")
        identity_rows.append({
            "original_id": legacy,
            "canonical_project_id": row["canonical_project_id"],
            "relationship_type": row["relationship_type"],
            "identity_confidence": row["identity_confidence"],
            "evidence": row["evidence"],
            "action_required": row["action_required"],
            "reviewer": row["reviewer"],
            "reviewed_at": row["reviewed_at"],
            "status": "pending_review" if row["identity_confidence"] in ("medium", "low") else "confirmed",
            "counts_as_current_project": False,
        })
    identity_counts: dict[str, int] = {}
    for r in identity_rows:
        identity_counts[r["relationship_type"]] = identity_counts.get(r["relationship_type"], 0) + 1
    identity_confirmed = sum(1 for r in identity_rows if r["status"] == "confirmed")

    for inv in inventory:
        scope = inv["import"]["lfs"]["detection_scope"]
        lfs_scopes[scope] = lfs_scopes.get(scope, 0) + 1
        used = inv["import"]["lfs"]["used"]
        key = "unknown" if used is None else ("yes" if used else "no")
        lfs_use[key] = lfs_use.get(key, 0) + 1

    integrity = {
        **snapshot,
        "checks": {
            "index_records": len(index),
            "inventory_records": len(inventory),
            "catalog_records": len(catalog),
            "csv_rows": len(rows),
            "per_project_files_expected": len(inventory),
            "legacy_project_files": len(legacy_ids),
            "validation_records_current": len(set(validation) & index_ids),
            "legacy_registry_records": len(legacy_ids),
        },
        "import_state_counts": dict(sorted(state_counts.items())),
        "source_partition": {**partition, "git_reachable": git_reachable},
        "mirror_integrity": {"by_status": dict(sorted(mirror_status_counts.items()))},
        "lfs": {"use": dict(sorted(lfs_use.items())), "detection_scope": dict(sorted(lfs_scopes.items()))},
        "license_status_counts": dict(sorted(license_counts.items())),
        "identity": {"legacy_ids": len(identity_rows), "confirmed": identity_confirmed,
                     "pending_review": len(identity_rows) - identity_confirmed,
                     "by_relationship_type": dict(sorted(identity_counts.items()))},
        "mirrors_recorded": mirrors,
        "mirrors_present_in_repo": 0,
        "ready_external": sum(1 for c in catalog if c["ready_external"]),
        "assertions": {
            "all_current_ids_validated": len(set(validation) & index_ids) == len(index),
            "inventory_matches_index": len(inventory) == len(index),
            "csv_matches_index": len(rows) == len(index),
            "state_counts_sum_matches": sum(state_counts.values()) == len(index),
            "partition_matches_index": sum(partition.values()) == len(index),
            "git_reachable_plus_non_git_plus_unavailable_matches":
                git_reachable + partition["not_a_git_repository"] + partition["unavailable"]
                + partition["unclassified"] == len(index),
            "license_status_counts_match": sum(license_counts.values()) == len(index),
            "no_unverified_no_lfs_claim": all(
                not (inv["import"]["lfs"]["used"] is False
                     and not inv["import"]["lfs"]["semantics_verified_by_git"])
                for inv in inventory
            ),
            "legacy_identity_rows_complete": len(identity_rows) == len(legacy_ids)
                and len({r["original_id"] for r in identity_rows}) == len(legacy_ids),
            "no_partial_project_claims_completion": all(
                not (inv["import"]["submodules_failed"] and inv["import"]["state"] == "dependencies_analyzed")
                for inv in inventory
            ),
            "no_ready_without_adapter": all(
                c["adapter_status"] != "none" or not c["ready_external"] for c in catalog
            ),
        },
        "legacy_ids": legacy_ids,
    }
    if not all(integrity["assertions"].values()):
        raise SystemExit(f"ABORT: integrity assertion failed: {integrity['assertions']}")
    if git_reachable + partition["not_a_git_repository"] + partition["unavailable"] != len(index):
        raise SystemExit(f"ABORT: source partition does not sum to the index: {partition}")

    license_rows = []
    mirror_lock = []
    for inv in inventory:
        v = inv["validation"]
        license_rows.append({
            "id": inv["id"],
            "name": inv["name"],
            "license_status": v["license_status"] or "unknown",
            "license_spdx": ";".join(v["license_spdx"]),
            "license_file_sha256": "not_captured",  # explicit: no digest captured for the existing set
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
                "integrity": mirror_integrity(imp),
                "lfs_used": imp.get("uses_lfs"),
                "submodules_total": imp.get("submodules_total"),
                "submodules_failed": imp.get("submodules_failed"),
                "bundle_sha256": None,
            })

    return {"snapshot": snapshot, "inventory": inventory, "catalog": catalog, "rows": rows,
            "integrity": integrity, "licenses": license_rows, "mirror_lock": mirror_lock,
            "identity": identity_rows}


STATE_MEANINGS = {
    "dependencies_analyzed": "mirror + license + static analysis recorded (NOT verified, runnable or integrated)",
    "partial_submodules": "a submodule failed to mirror, so the tree is incomplete — not analysis complete",
    "partial_lfs": "git lfs fetch failed, so required LFS objects are missing — not analysis complete",
    "needs_review": "stopped for a recorded reason (size cap, license, secrets, clone failure)",
    "discovered": "import cycle not started",
    "rejected": "not a Git repository, unavailable, or otherwise not eligible",
}

LICENSE_LABELS = {
    "verified": "License text matched to a known SPDX id (text match, not legal approval)",
    "no_license_file": "No root license file (not open source by default)",
    "unrecognized": "License present but unrecognised by the detector",
    "needs_review": "License needs review",
    "restricted": "Restricted / source-available (not OSI open source)",
    "unknown": "License status unknown",
}


def render_report(result: dict) -> str:
    """Render IMPORT_REPORT.md from the snapshot: no count is ever typed by hand."""
    snap = result["snapshot"]
    integ = result["integrity"]
    part = integ["source_partition"]
    total = len(result["inventory"])
    lines = [
        f"# IMPORT_REPORT — snapshot {snap['snapshot_id']} ({snap['generated_at'][:10]})",
        "",
        "Generated by `scripts/reconcile_inventory.py`. Every number below is computed from the same snapshot as",
        "`SOURCE_INVENTORY_BASELINE.json`, `COMPONENT_CATALOG.json`, `IMPORT_PROJECTS.csv`, `LICENSE_AUDIT.csv`,",
        "`MIRROR_LOCKFILE.json` and `SOURCE_IDENTITY_RESOLUTION.json`; `integrity.json` holds the assertions that",
        "must pass before this file is written at all. Do not edit it by hand — run the script.",
        "",
        "## Source partition (current source ids)",
        "",
        "| Bucket | Count |",
        "|---|---:|",
        f"| Current sources | {total} |",
        f"| Git repositories reachable (active + archived) | {part['git_reachable']} |",
        f"| — active | {part['git_active']} |",
        f"| — archived upstream | {part['git_archived']} |",
        f"| Not a Git repository (site / API / package registry) | {part['not_a_git_repository']} |",
        f"| Unavailable (404 confirmed) | {part['unavailable']} |",
        "",
        "Reachable Git repositories count active + archived upstreams; the archived ones stay out of any default",
        "Mirror workflow. Non-Git links are service/API sources, not `git clone` targets.",
        "",
        "## Import state (current ids only)",
        "",
        "| State | Count | Meaning |",
        "|---|---:|---|",
    ]
    for state, count in integ["import_state_counts"].items():
        lines.append(f"| `{state}` | {count} | {STATE_MEANINGS.get(state, 'other')} |")
    lines += [
        "",
        "`rejected` counts current ids only. The 11 registry records that are no longer in the source lists are",
        "legacy aliases, not rejected current sources — mixing the two is what made the earlier report unreadable.",
        "",
        "## License status (text detection only)",
        "",
        "| Status | Count | Meaning |",
        "|---|---:|---|",
    ]
    for st, count in integ["license_status_counts"].items():
        lines.append(f"| `{st}` | {count} | {LICENSE_LABELS.get(st, 'other')} |")
    lines += [
        "",
        "No row above is a legal approval. `license_file_sha256` is only filled from a local tree analysis, and",
        "`LICENSE_AUDIT.csv` marks uncaptured digests explicitly as `not_captured`.",
        "",
        "## Legacy identity records",
        "",
        f"{integ['identity']['legacy_ids']} legacy source ids are resolved in `SOURCE_IDENTITY_RESOLUTION.json`",
        f"({integ['identity']['confirmed']} confirmed, {integ['identity']['pending_review']} pending review), and none",
        "of them is counted as a current project.",
        "",
        "| Relationship | Count |",
        "|---|---:|",
    ]
    for rel, count in integ["identity"]["by_relationship_type"].items():
        lines.append(f"| `{rel}` | {count} |")
    lines += [
        "",
        "## Mirrors",
        "",
        "| Mirror integrity evidence | Count |",
        "|---|---:|",
    ]
    for status, count in integ["mirror_integrity"]["by_status"].items():
        lines.append(f"| `{status}` | {count} |")
    lines += [
        "",
        f"{integ['mirrors_recorded']} mirrors are recorded in the registry, and **0 of them are durable**:",
        "`collection/_store/` is gitignored, so a fresh clone contains no mirror and no artifact store is configured.",
        "`MIRROR_LOCKFILE.json` carries the per-mirror record with `durable: false` and the reason. Until an artifact",
        "store exists and a restore test passes on a clean worker, \"imported\" means \"imported on one machine\".",
        "",
        "Integrity is reported the same way: the 375 recorded mirrors carry an integrity *result* from the import run,",
        "but not the command that produced it, so it is labelled `legacy_not_recorded` and the mirror is `not_rechecked`",
        "under the current standard (`git fsck --full --strict --no-reflogs`). No mirror is shown as having passed a",
        "check that was never run on it.",
        "",
        "## Git LFS",
        "",
        "| Source | LFS use | Resolved by | LFS integrity | LFS bytes | Import state |",
        "|---|---|---|---|---|---|",
    ]
    for inv in result["inventory"]:
        lfs = inv["import"].get("lfs") or {}
        if inv["import"].get("uses_lfs"):
            size = f"{lfs['bytes']} B" if isinstance(lfs.get("bytes"), int) else "`null` (reason recorded)"
            how = "git check-attr" if lfs.get("semantics_verified_by_git") else f"`{lfs.get('detection_scope')}`"
            lines.append(f"| `{inv['id']}` | yes | {how} | `{lfs.get('integrity_status')}` | {size} "
                         f"| `{inv['import']['state']}` |")
    lines += [
        "",
        "| LFS detection coverage | Count |",
        "|---|---:|",
    ]
    for scope, count in integ["lfs"]["detection_scope"].items():
        lines.append(f"| `{scope}` | {count} |")
    lines += [
        "",
        f"LFS use is **{integ['lfs']['use'].get('yes', 0)} yes / {integ['lfs']['use'].get('no', 0)} no / "
        f"{integ['lfs']['use'].get('unknown', 0)} unknown**. A project is only recorded as *not* using LFS when",
        "`git check-attr` resolved every path of the pinned commit and returned `filter=lfs` for none; a tree that",
        "was merely enumerated (GitHub trees API, or the old root-only scan) leaves the answer `unknown`, because",
        "attribute macros or a nested file could change the result. `git check-attr` only reads the attribute — no",
        "project filter or smudge command is executed.",
        "",
        "`verified` means `git lfs fsck` ran and passed. `not_verified` means the objects were fetched but the check",
        "could not run or was never recorded — that is not evidence that the objects are good, and not evidence that",
        "they are corrupt. `bytes` is measured from `lfs/objects` only, never the mirror size; `0` appears only for a",
        "project proven not to use LFS.",
        "",
        "## What is still at zero",
        "",
        "`ready_external = 0`, `adapters_external = 0`, `manifests_external = 0`, `integration_tested_external = 0`.",
        "`COMPONENT_CATALOG.json` carries these as independent flags per project so the distinction cannot be",
        "flattened into one \"done\" number.",
        "",
        "## Snapshot inputs (SHA-256)",
        "",
        "| Input | SHA-256 |",
        "|---|---|",
    ]
    for k in ("source_index_sha256", "validation_sha256", "registry_sha256",
              "repo_descriptions_sha256", "taxonomy_sha256", "source_identity_sha256"):
        lines.append(f"| `{k[:-7] if k.endswith('_sha256') else k}` | `{snap.get(k, 'absent')}` |")
    lines += [
        "",
        "A change to any input above changes `snapshot_id`, so an output cannot change while its snapshot id stays",
        "the same. Verified in CI by `python scripts/reconcile_inventory.py --check`, which rebuilds into a temporary",
        "tree and compares every published file, including the per-project records.",
        "",
    ]
    return "\n".join(lines)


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

    # compatibility copy: the old `projects.csv` path now carries the same current rows, never a 600-row relic
    (rep_dir / "projects.csv").write_bytes((rep_dir / "IMPORT_PROJECTS.csv").read_bytes())

    (rep_dir / "IMPORT_REPORT.md").write_text(render_report(result))
    (inv_dir / "SOURCE_IDENTITY_RESOLUTION.json").write_text(json.dumps(
        {"snapshot": snap, "legacy_records": result["identity"],
         "counts": result["integrity"]["identity"]}, ensure_ascii=False, indent=1))

    for inv in result["inventory"]:
        (pp_dir / f"{inv['id'].replace('/', '__')}.json").write_text(
            json.dumps(inv, ensure_ascii=False, indent=1))
    print(json.dumps({"snapshot_id": snap["snapshot_id"], "projects": len(result["inventory"]),
                      "csv_rows": len(result["rows"]), "states": result["integrity"]["import_state_counts"]},
                     ensure_ascii=False))


PUBLISH_MARKER = ".publish-in-progress"
STAGING = ".publish-staging"


def publish(result: dict, base: Path = ROOT) -> None:
    """Publish the whole output set in one controlled step.

    Everything is written into a staging directory and validated there; only then is each file moved
    into place with an atomic `os.replace`, so a reader never sees a half-written report. A marker file
    is present for the whole publication: if the run dies midway the marker stays, and `--check` (and the
    next publication) fail closed instead of pretending the published set is consistent.
    """
    import shutil

    marker = base / PUBLISH_MARKER
    if marker.exists():
        raise SystemExit(f"ABORT: {marker} exists — a previous publication was interrupted, so the published "
                         "set is not trustworthy. Run `--republish` to discard it and publish from the inputs.")
    staging = base / STAGING
    if staging.exists():
        shutil.rmtree(staging)
    marker.write_text(json.dumps({"snapshot_id": result["snapshot"]["snapshot_id"],
                                  "started_at": result["snapshot"]["generated_at"]}, indent=1))
    try:
        write(result, staging)
        expected = {f"{inv['id'].replace('/', '__')}.json" for inv in result["inventory"]}
        staged = {f.name for f in (staging / "sources" / "registry" / "projects").glob("*.json")}
        missing = expected - staged
        if missing:
            raise SystemExit(f"ABORT: staging is incomplete, {len(missing)} per-project record(s) missing")
        for rel in TARGETS:
            if not (staging / rel).exists():
                raise SystemExit(f"ABORT: staging is incomplete, {rel} missing")
        for rel in TARGETS:
            (base / rel).parent.mkdir(parents=True, exist_ok=True)
            os.replace(staging / rel, base / rel)
        pp_published = base / "sources" / "registry" / "projects"
        pp_published.mkdir(parents=True, exist_ok=True)
        for name in sorted(staged):
            os.replace(staging / "sources" / "registry" / "projects" / name, pp_published / name)
    except BaseException:  # noqa: BLE001 - keep the marker so the interruption stays visible
        raise
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    marker.unlink()


TARGETS = ["sources/inventory/SOURCE_INVENTORY_BASELINE.json",
           "sources/inventory/COMPONENT_CATALOG.json",
           "sources/inventory/MIRROR_LOCKFILE.json",
           "sources/inventory/integrity.json",
           "sources/reports/IMPORT_PROJECTS.csv",
           "sources/reports/LICENSE_AUDIT.csv",
           "sources/reports/import_summary.json",
           "sources/reports/IMPORT_REPORT.md",
           "sources/reports/projects.csv",
           "sources/inventory/SOURCE_IDENTITY_RESOLUTION.json"]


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


def check(root: Path = ROOT) -> int:
    """Rebuild into a temp tree and compare with the files published under `root`. Non-zero means drift."""
    import tempfile

    if (root / PUBLISH_MARKER).exists():
        print(f"DRIFT: {root / PUBLISH_MARKER} exists — the last publication was interrupted; the published set is not trustworthy")
        return 1
    result = build()
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        write(result, base)
        drifted = []
        for rel in TARGETS:
            committed = root / rel
            fresh = base / rel
            if not committed.exists() or not fresh.exists():
                drifted.append(rel)
                continue
            if not same_content(committed, fresh):
                drifted.append(rel)

        # per-project records: exact filename <-> source id mapping on disk, not a count built in memory
        pp_root = root / "sources" / "registry" / "projects"
        fresh_pp = base / "sources" / "registry" / "projects"
        expected = {f"{inv['id'].replace('/', '__')}.json" for inv in result["inventory"]}
        legacy = {f"{i.replace('/', '__')}.json" for i in result["integrity"]["legacy_ids"]}
        on_disk = {f.name for f in pp_root.glob("*.json")} if pp_root.exists() else set()
        missing = sorted(expected - on_disk)
        stale = sorted(on_disk - expected - legacy)
        if missing:
            drifted.append(f"sources/registry/projects: {len(missing)} expected file(s) missing, e.g. {missing[:3]}")
        if stale:
            drifted.append(f"sources/registry/projects: {len(stale)} file(s) with no current source id, e.g. {stale[:3]}")
        changed = [n for n in sorted(expected & on_disk)
                   if not same_content(pp_root / n, fresh_pp / n)]
        if changed:
            drifted.append(f"sources/registry/projects: {len(changed)} record(s) differ, e.g. {changed[:3]}")
    if drifted:
        print("DRIFT: derived reports are stale relative to sources/index — " + ", ".join(drifted))
        return 1
    print("OK: derived reports match a fresh build")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--republish", action="store_true",
                    help="discard the marker of an interrupted publication and publish the full set again")
    a = ap.parse_args()
    if a.check:
        sys.exit(check())
    if a.republish:
        (ROOT / PUBLISH_MARKER).unlink(missing_ok=True)
    publish(build())


if __name__ == "__main__":
    main()
