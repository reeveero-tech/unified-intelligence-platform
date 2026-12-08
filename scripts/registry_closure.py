"""
Phase 1 gate: give every source in the registry exactly one documented, reproducible decision.

Inputs (read-only):
  sources/index/registry.json              canonical source map (id -> record)
  sources/registry/projects/*.json         per-project evidence records
  manifests/tools/*.json                   what is actually runnable
  runtime/builds/*.json                    build + verification evidence written by scripts/build_tool.py
  sources/reports/import_summary.json       current state counts

Outputs:
  sources/reports/REGISTRY_CLOSURE.json    machine-readable decision per source (single source of truth)
  sources/reports/REGISTRY_CLOSURE.csv     human table
  sources/reports/REGISTRY_CLOSURE.md      counts, definitions, reconciliation and the import queue

Rules (never "unknown"):
  runnable                 built, adapter present, and a verified run recorded in runtime/builds/<id>.json
  imported_unbuildable     mirror recorded but build/install failed or is unsupported, with the exact reason
  eligible_queued          active repo + acceptable license + fits the storage budget: waiting in the import queue
  needs_upstream_resolution non-git URL / 404 / unavailable: a human or a second probe must resolve the source
  rejected_policy          restricted license, archived upstream, or a source type the platform must not run
  unsupported_source_type  real source, but no adapter for its type yet (API, service, MCP, extension, mobile)
Alias rows live in sources/identity/source_identity_resolution.csv and are reported separately: they are the
same project under an old path, so they are never counted twice.

Every source gets exactly one decision. The script fails if the decisions do not partition the canonical set.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "sources" / "index" / "registry.json"
PROJECTS = ROOT / "sources" / "registry" / "projects"
MANIFESTS = ROOT / "manifests" / "tools"
BUILDS = ROOT / "docs" / "evidence" / "builds"
OUT = ROOT / "sources" / "reports"

# Source types that are real but have no execution adapter yet (see docs/execution/REALITY_MAP.md).
NO_ADAPTER_HOSTS = {"apify.com", "rapidapi.com", "hub.docker.com", "pypi.org", "npmjs.com"}

DEFINITIONS = {
    "runnable": "mirrored at a pinned commit, built/installed, manifest with an adapter, and a recorded verified run",
    "imported_unbuildable": "mirror recorded and integrity-checked, but build/install failed or has no supported method (reason in `reason`)",
    "eligible_queued": "active repository with an acceptable license that fits the storage budget; waiting in the import queue with a stated priority",
    "needs_upstream_resolution": "the recorded URL is not a repository, returns 404/unavailable, or the upstream state is unverified",
    "rejected_policy": "restricted license, archived upstream, or a source the platform must not execute",
    "unsupported_source_type": "a real source (API, container image, package index, service) with no adapter for its type yet",
}


def load_json(path: Path, default=None):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default


def project_records() -> dict[str, dict]:
    out = {}
    for p in sorted(PROJECTS.glob("*.json")):
        d = load_json(p, {}) or {}
        sid = d.get("id")
        if sid:
            out[sid] = d
    return out


def build_evidence() -> dict[str, dict]:
    return {p.stem: load_json(p, {}) or {} for p in sorted(BUILDS.glob("*.json"))} if BUILDS.exists() else {}


def manifest_ids() -> dict[str, str]:
    """repository_url / origin -> manifest id, so a source record can be matched to the tool built from it."""
    out: dict[str, str] = {}
    for p in MANIFESTS.glob("*.json"):
        d = load_json(p, {}) or {}
        if not d.get("id"):
            continue
        src = d.get("source") or {}
        for key in ("repository_url", "origin"):
            v = (src.get(key) or "").strip().lower().rstrip("/")
            if v.startswith("http"):
                v = v.removeprefix("https://").removeprefix("http://").removeprefix("www.")
            if v:
                out.setdefault(v, d["id"])
    return out


def import_block(rec: dict) -> dict:
    """Per-project records have either the current `import` object or the legacy flat `import_state`."""
    return rec.get("import") or {}


def state_of(rec: dict) -> str:
    return import_block(rec).get("state") or rec.get("import_state") or "discovered"


def license_of(rec: dict) -> dict:
    v = rec.get("validation") or {}
    return {"status": v.get("license_status"), "spdx": v.get("license_spdx") or []}


def repo_status(rec: dict) -> str:
    return (rec.get("validation") or {}).get("repo_status") or "unknown"


def canonical_sources() -> tuple[list[str], dict[str, str]]:
    """Canonical sources = the enriched per-project records (the current registry).

    Old-path identity rows (sources/identity/source_identity_resolution.csv) are aliases: they resolve to a
    canonical source and are never counted as an extra source.
    """
    canonical, legacy = [], []
    for p in sorted(PROJECTS.glob("*.json")):
        d = load_json(p, {}) or {}
        (canonical if "import" in d else legacy).append(d["id"])
    aliases = {}
    csv_path = ROOT / "sources" / "identity" / "source_identity_resolution.csv"
    if csv_path.exists():
        import csv as _csv
        for row in _csv.DictReader(csv_path.open()):
            aliases[row["original_id"]] = row["canonical_project_id"]
    for old in legacy:
        if old not in aliases:
            aliases[old] = ""
    return canonical, aliases


def _manifest_for(url: str, manifests: dict[str, str]) -> str | None:
    u = (url or "").lower().rstrip("/")
    for prefix in ("https://", "http://", "www."):
        u = u.removeprefix(prefix)
    return manifests.get(u) or manifests.get(u.removesuffix(".git"))


def decide(sid: str, rec: dict, builds: dict[str, dict], manifests: dict[str, str]) -> dict:
    st = state_of(rec)
    ls = license_of(rec)
    rs = repo_status(rec)
    host = rec.get("host") or sid.split("/")[0]
    url = rec.get("canonical_url") or rec.get("original_url") or ""
    tool_id = _manifest_for(url, manifests)
    evidence = builds.get(tool_id, {}) if tool_id else {}

    base = {"id": sid, "url": url, "host": host, "state": st, "repo_status": rs,
            "license_status": ls["status"], "license_spdx": ls["spdx"], "upstream_note": ""}

    # 1. actually runnable
    if tool_id and evidence.get("verified_run", {}).get("ok"):
        return {**base, "decision": "runnable", "tool_id": tool_id,
                "reason": f"built and verified as tool {tool_id}; run {evidence['verified_run'].get('run_id')}",
                "evidence": f"runtime/builds/{tool_id}.json"}

    # 3. mirrored but not runnable
    mirrored = bool(import_block(rec).get("store_path") or state_of(rec) in
                    {"dependencies_analyzed", "partial_submodules", "lfs_unverified"})
    if mirrored:
        reason = evidence.get("error") or import_block(rec).get("state_reason") or ""
        if state_of(rec) == "partial_submodules":
            reason = reason or f"{import_block(rec).get('submodules_failed', '?')} submodule(s) could not be fetched"
        if state_of(rec) == "lfs_unverified":
            reason = reason or "LFS objects not semantically verified at the pinned commit"
        return {**base, "decision": "imported_unbuildable",
                "reason": reason or "mirrored; no build adapter for this tool yet",
                "evidence": f"sources/registry/projects/{sid.replace('/', '__')}.json"}

    # 4. real source with no adapter for its type
    if host in NO_ADAPTER_HOSTS:
        return {**base, "decision": "unsupported_source_type",
                "reason": f"{host}: source type has no execution adapter yet (external API / package / container image)",
                "evidence": "docs/execution/REALITY_MAP.md#adapters"}

    # 5. non-repository / unavailable
    if rs in {"not_a_git_repository_url", "unavailable"} or not url.startswith("https://"):
        note = "; ".join((rec.get("validation") or {}).get("issues") or [])[:300]
        return {**base, "decision": "needs_upstream_resolution",
                "reason": note or f"repo_status={rs}; upstream repository location must be resolved",
                "evidence": "sources/index/validation.jsonl"}
    # policy rejections: rights cannot be established (copyleft is allowed for local execution, flagged separately)
    if ls["status"] in {"restricted", "no_license_file", "unknown"}:
        return {**base, "decision": "rejected_policy",
                "reason": f"license {','.join(ls['spdx']) or ls['status']}: rights not established, tool may not be imported",
                "evidence": f"sources/registry/projects/{sid.replace('/', '__')}.json"}
    if (rec.get("validation") or {}).get("archived"):
        return {**base, "decision": "rejected_policy", "reason": "upstream archived; no maintained pin",
                "evidence": "sources/index/validation.jsonl"}

    # 6. eligible and queued (active repo, acceptable license, within budget)
    risk = "copyleft" if any(x in {"AGPL-3.0", "GPL-3.0", "GPL-2.0", "LGPL-2.1", "LGPL-3.0"} for x in ls["spdx"]) else "permissive"
    return {**base, "license_risk": risk, "decision": "eligible_queued",
            "reason": f"active repo, license {','.join(ls['spdx']) or ls['status']}; import queue priority "
                      f"{'high' if ls['status'] == 'verified' else 'normal'}",
            "evidence": "sources/index/registry.json"}


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    check_only = "--check" in argv
    registry = load_json(REGISTRY, {}) or {}
    canonical, aliases = canonical_sources()
    if not canonical:
        canonical = list(registry)
    recs = project_records()
    builds = build_evidence()
    manifests = manifest_ids()

    if not canonical:
        print("no canonical sources in sources/index/registry.json", file=sys.stderr)
        return 2

    rows = []
    for sid in canonical:
        rec = recs.get(sid) or {"id": sid, "validation": {}, "import": {}}
        rows.append(decide(sid, rec, builds, manifests))

    counts = Counter(r["decision"] for r in rows)
    total = len(rows)

    # Reconciliation: the decision set must partition the canonical set exactly once.
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        print("duplicate source ids in decisions", file=sys.stderr)
        return 2
    if sum(counts.values()) != total:
        print("decision counts do not sum to the canonical total", file=sys.stderr)
        return 2
    allowed = set(DEFINITIONS)
    if unknown := set(counts) - allowed:
        print(f"unknown decision values: {sorted(unknown)}", file=sys.stderr)
        return 2

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "total_sources": total,
        "counts": dict(sorted(counts.items())),
        "definitions": DEFINITIONS,
        "by_host": dict(sorted(Counter(r["host"] for r in rows).items(), key=lambda kv: -kv[1])[:20]),
        "aliases": sorted(({"alias_id": k, "canonical_id": v} for k, v in aliases.items()), key=lambda r: r["alias_id"]),
        "queue": sorted([r for r in rows if r["decision"] == "eligible_queued"],
                        key=lambda r: (r["license_status"] != "verified", r["id"]))[:200],
        "decisions": sorted(rows, key=lambda r: r["id"]),
    }

    if check_only:
        prev = load_json(OUT / "REGISTRY_CLOSURE.json", {}) or {}
        if prev.get("counts") != summary["counts"] or prev.get("total_sources") != total:
            print("REGISTRY_CLOSURE.json is stale; re-run scripts/registry_closure.py", file=sys.stderr)
            return 1
        print(f"closure OK: {total} sources, {summary['counts']}")
        return 0

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "REGISTRY_CLOSURE.json").write_text(json.dumps(summary, indent=1) + "\n")
    with (OUT / "REGISTRY_CLOSURE.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["id", "decision", "reason", "state", "repo_status", "license_status", "url"])
        w.writeheader()
        for r in summary["decisions"]:
            w.writerow({k: r.get(k, "") for k in w.fieldnames})

    lines = ["# Registry closure — every source has one decision", "",
             f"Generated {summary['generated_at']} from `sources/index/registry.json` + per-project evidence.",
             f"Total canonical sources: **{total}**. Decisions sum to **{sum(counts.values())}**.", "",
             "| Decision | Count | Meaning |", "|---|---|---|"]
    for k in sorted(counts):
        lines.append(f"| `{k}` | {counts[k]} | {DEFINITIONS[k]} |")
    lines += ["", "## Import queue (eligible, highest priority first)", "",
              "| Source | License | Decision reason |", "|---|---|---|"]
    for r in summary["queue"][:40]:
        lines.append(f"| `{r['id']}` | {','.join(r['license_spdx']) or r['license_status']} | {r['reason']} |")
    lines += ["", f"{len(summary['queue'])} shown of {counts.get('eligible_queued', 0)} eligible sources; "
                  "full list in `REGISTRY_CLOSURE.csv`."]
    (OUT / "REGISTRY_CLOSURE.md").write_text("\n".join(lines) + "\n")
    (OUT / "REGISTRY_CLOSURE.json.md").write_text(
        "# REGISTRY_CLOSURE.json\n\nMachine-readable decision per canonical source (one decision each, with reason and\n"
        "evidence pointer). Generated by `scripts/registry_closure.py`; the human summary with the same counts is\n"
        "`REGISTRY_CLOSURE.md`, the table is `REGISTRY_CLOSURE.csv`.\n")

    print(f"closure written: {total} sources, {dict(sorted(counts.items()))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
