"""
Script: import_report
Status: IMPLEMENTED. Builds the acceptance numbers and per-project records from the source index, validation
results and import registry. Outputs:
  sources/reports/import_summary.json   all counters (never merged into one "imported N" number)
  sources/reports/projects.csv          one row per unique project
  sources/registry/projects/<id>.json   one independent record per project
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDX = ROOT / "sources" / "index"
OUTR = ROOT / "sources" / "reports"
OUTP = ROOT / "sources" / "registry" / "projects"
FIELDS = ["id", "name", "original_url", "canonical_url", "owner", "host", "categories", "license_spdx", "license_status",
          "language", "ecosystems", "default_branch", "pinned_commit", "repo_status", "import_state", "verification",
          "uip_compatibility", "integration_state", "store_size_mb", "submodules", "uses_lfs", "install_hooks_flagged",
          "secret_hits", "issues"]


def main() -> None:
    summ = json.loads((IDX / "summary.json").read_text())
    val = {json.loads(l)["id"]: json.loads(l) for l in (IDX / "validation.jsonl").read_text().splitlines() if l.strip()}
    reg = json.loads((IDX / "registry.json").read_text())
    OUTR.mkdir(parents=True, exist_ok=True)
    OUTP.mkdir(parents=True, exist_ok=True)
    rows = []
    for pid, r in sorted(reg.items()):
        v = val.get(pid, {})
        imported = bool(r.get("store_path"))
        row = {
            "id": pid, "name": r["name"], "original_url": r["original_url"],
            "canonical_url": v.get("resolved_url") or r.get("canonical_url"), "owner": r.get("owner"), "host": r["host"],
            "categories": r.get("categories", []), "license_spdx": v.get("license_spdx", []),
            "license_status": v.get("license_status"), "language": r.get("language"),
            "ecosystems": r.get("ecosystems", []), "default_branch": v.get("default_branch"),
            "pinned_commit": r.get("pinned_commit") or v.get("head_commit"), "repo_status": v.get("repo_status"),
            "import_state": r.get("import_state"),
            "verification": r.get("integrity", "not_imported") if imported else "not_imported",
            "uip_compatibility": ("candidate:" + ",".join(r.get("ecosystems", []))) if imported else "unknown",
            "integration_state": "not_integrated (untrusted runner required)",
            "store_size_mb": r.get("store_size_mb"), "submodules": len(r.get("submodules", [])),
            "uses_lfs": r.get("uses_lfs"), "install_hooks_flagged": r.get("install_hooks_flagged", []),
            "secret_hits": len((r.get("secret_scan") or {}).get("hits", [])),
            "issues": v.get("issues", []) + r.get("review_reasons", []) + ([r["history"][-1]["note"]]
                                                                         if r.get("import_state") in ("needs_review", "rejected") and r.get("history") else []),
        }
        rows.append(row)
        (OUTP / (pid.replace("/", "__") + ".json")).write_text(json.dumps({**r, "validation": v, "summary": row},
                                                                            indent=1, ensure_ascii=False))
    with (OUTR / "projects.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        for row in rows:
            w.writerow({k: "; ".join(map(str, row[k])) if isinstance(row[k], list) else row[k] for k in FIELDS})
    st = Counter(r["import_state"] for r in rows)
    s = {
        "source_lists": summ["lists"], "total_entries_in_sources": summ["occurrences"],
        "unique_projects_after_dedup": summ["unique"], "duplicates_removed": summ["occurrences"] - summ["unique"],
        "renamed_or_transferred": sum(1 for v in val.values() if v.get("renamed_to")),
        "reachable": sum(1 for v in val.values() if v.get("repo_status") in ("active", "archived")),
        "unavailable": sum(1 for v in val.values() if v.get("repo_status") == "unavailable"),
        "not_a_repository_url": sum(1 for v in val.values() if v.get("repo_status") == "not_a_git_repository_url"),
        "archived": sum(1 for v in val.values() if v.get("repo_status") == "archived"),
        "license_verified": sum(1 for v in val.values() if v.get("license_status") == "verified"),
        "license_unclear": sum(1 for v in val.values() if v.get("license_status") in ("no_license_file", "unrecognized", "unknown", "needs_review")),
        "license_restricted": sum(1 for v in val.values() if v.get("license_status") == "restricted"),
        "actually_imported_full_mirror": sum(1 for r in rows if r["verification"] != "not_imported"),
        "integrity_ok": sum(1 for r in rows if r["verification"] == "ok"),
        "deferred_size_cap": sum(1 for r in reg.values() if r.get("import_state") == "needs_review" and not r.get("store_path")
                                 and "exceeds" in (r.get("history") or [{}])[-1].get("note", "")),
        "rejected": st.get("rejected", 0), "import_states": dict(st),
        "with_install_hooks_flagged": sum(1 for r in rows if r["install_hooks_flagged"]),
        "with_secret_like_hits": sum(1 for r in rows if r["secret_hits"]),
        "manifests_validated_external": 0, "adapters_created_external": 0, "integration_tested_external": 0,
        "ready_external": 0,
        "categories": dict(Counter(c for r in rows for c in r["categories"])),
    }
    (OUTR / "import_summary.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
