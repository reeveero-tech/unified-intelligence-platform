"""
Script: classify_projects
Status: IMPLEMENTED. Multi-label taxonomy (config/taxonomy.json): each project gets 1..n category ids from
keyword rules over its name, repo id and detected ecosystems. A project is stored ONCE; categories are labels.
Output: `categories` field in sources/index/registry.json. Unmatched projects get `uncategorized` (manual review).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAX = json.loads((ROOT / "config" / "taxonomy.json").read_text())


def classify(rec: dict) -> list[str]:
    text = f"{rec.get('name', '')} {rec['id']}".lower()
    cats = [c["id"] for c in TAX["categories"] if any(re.search(k, text) for k in c["keywords"])]
    return cats or ["uncategorized"]


def main() -> None:
    p = ROOT / "sources" / "index" / "registry.json"
    reg = json.loads(p.read_text())
    for rec in reg.values():
        rec["categories"] = classify(rec)
    p.write_text(json.dumps(reg, indent=1, ensure_ascii=False))
    from collections import Counter
    print(json.dumps(Counter(c for r in reg.values() for c in r["categories"]), indent=1))


if __name__ == "__main__":
    main()
