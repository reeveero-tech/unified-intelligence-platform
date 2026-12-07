"""
Script: index_sources
Status: IMPLEMENTED. Reads every sources/lists/*.md (markdown list items `N. [Name](url)` or bare URLs),
normalizes URLs to a canonical key (host/owner/repo, lowercase, no .git / trailing slash / tree paths),
detects duplicates across and within lists, keeps every original occurrence, and writes
sources/index/source_index.json (one record per unique project) + sources/index/duplicates.json.
Idempotent: re-running rewrites the index from the lists; it never touches import state.
Tests: tests/unit/test_import_pipeline.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
LISTS = ROOT / "sources" / "lists"
OUT = ROOT / "sources" / "index"
ITEM = re.compile(r"^\s*(?:\d+\.|[-*])\s*\[(?P<name>[^\]]+)\]\((?P<url>[^)\s]+)\)")
BARE = re.compile(r"^\s*(?:\d+\.|[-*])?\s*(?P<url>https?://\S+)\s*$")


def canonical(url: str) -> tuple[str, str | None, str | None]:
    u = urlparse(url.strip())
    host = u.netloc.lower().removeprefix("www.")
    parts = [p for p in u.path.split("/") if p]
    if host in ("github.com", "codeberg.org", "gitlab.com") and len(parts) >= 2:
        owner, repo = parts[0], parts[1].removesuffix(".git")
        if host == "gitlab.com":  # gitlab supports nested groups: keep path until '/-/'
            path = parts[: parts.index("-")] if "-" in parts else parts
            owner, repo = "/".join(path[:-1]), path[-1].removesuffix(".git")
        return f"{host}/{owner}/{repo}".lower(), owner, repo
    return (host + "/" + "/".join(parts)).rstrip("/").lower(), None, None


def parse(path: Path) -> list[dict]:
    rows = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        m = ITEM.match(line) or BARE.match(line)
        if m:
            url = m.group("url")
            rows.append({"name": (m.groupdict().get("name") or url).strip(), "url": url, "list": path.name, "line": n})
    return rows


def build() -> dict:
    occurrences = [r for p in sorted(LISTS.glob("*.md")) for r in parse(p)]
    index: dict[str, dict] = {}
    for occ in occurrences:
        key, owner, repo = canonical(occ["url"])
        host = key.split("/")[0]
        rec = index.setdefault(key, {"id": key, "name": occ["name"], "original_url": occ["url"],
                                     "canonical_url": "https://" + key if owner else occ["url"],
                                     "host": host, "owner": owner, "repo": repo,
                                     "vcs": "git" if owner else "unknown", "occurrences": []})
        rec["occurrences"].append(occ)
    dups = {k: v["occurrences"] for k, v in index.items() if len(v["occurrences"]) > 1}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "source_index.json").write_text(json.dumps(sorted(index.values(), key=lambda r: r["id"]), indent=1,
                                                       ensure_ascii=False))
    (OUT / "duplicates.json").write_text(json.dumps(dups, indent=1, ensure_ascii=False))
    summary = {"lists": sorted(p.name for p in LISTS.glob("*.md")), "occurrences": len(occurrences),
               "unique": len(index), "duplicate_keys": len(dups),
               "by_host": {h: sum(1 for r in index.values() if r["host"] == h) for h in sorted({r["host"] for r in index.values()})}}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    return summary


if __name__ == "__main__":
    json.dump(build(), sys.stdout, indent=1)
