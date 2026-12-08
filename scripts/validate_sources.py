"""
Script: validate_sources
Status: IMPLEMENTED. For every record in sources/index/source_index.json, without any credentials:
  - reachability + canonical location (HTTP redirects reveal renamed/transferred repos)
    A throttled forge (HTTP 403/429 after retries) is recorded as `rate_limited`, never as `unavailable`.
  - archived flag (forge page banner), default branch + HEAD commit (`git ls-remote --symref`)
  - license: fetches LICENSE/COPYING/NOTICE candidates at that exact commit and classifies SPDX by text signature.
    A project is only "license_verified" when a license FILE was found and classified; otherwise needs_review.
Resumable: results are appended to sources/index/validation.jsonl; already-validated ids are skipped.
Usage: python scripts/validate_sources.py [--workers 16] [--limit N] [--retry-failed]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDX = ROOT / "sources" / "index"
OUT = IDX / "validation.jsonl"
UA = {"User-Agent": "uip-source-validator/1.0"}
LICENSE_FILES = ["LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE", "LICENSE.rst", "COPYING", "COPYING.md",
                 "COPYING.txt", "LICENSE-MIT", "LICENSE-APACHE", "license", "License.txt", "LICENSE.TXT"]
SIGS = [  # ordered: most specific first
    ("AGPL-3.0", r"GNU AFFERO GENERAL PUBLIC LICENSE"),
    ("LGPL-3.0", r"GNU LESSER GENERAL PUBLIC LICENSE\s+Version 3"),
    ("LGPL-2.1", r"GNU LESSER GENERAL PUBLIC LICENSE\s+Version 2\.1|GNU Lesser General Public License.{0,40}2\.1"),
    ("GPL-3.0", r"GNU GENERAL PUBLIC LICENSE\s+Version 3"),
    ("GPL-2.0", r"GNU GENERAL PUBLIC LICENSE\s+Version 2"),
    ("Apache-2.0", r"Apache License\s*,?\s*Version 2\.0"),
    ("MPL-2.0", r"Mozilla Public License,?\s+(?:v\.|version)\s*2\.0"),
    ("EPL-2.0", r"Eclipse Public License\s*-?\s*v?\s*2\.0"),
    ("BSD-3-Clause", r"Neither the name of .{0,200} nor the names of (?:its|their)? ?contributors"),
    ("BSD-2-Clause", r"Redistributions in binary form must reproduce"),
    ("MIT", r"Permission is hereby granted, free of charge"),
    ("ISC", r"Permission to use, copy, modify, and(?:/or)? distribute this software for any purpose"),
    ("Unlicense", r"This is free and unencumbered software released into the public domain"),
    ("BSL-1.0", r"Boost Software License"),
    ("CC0-1.0", r"CC0 1\.0 Universal"),
    ("Zlib", r"This software is provided 'as-is', without any express or implied"),
    ("BUSL-1.1", r"Business Source License"),
    ("Elastic-2.0", r"Elastic License 2\.0"),
    ("SSPL-1.0", r"Server Side Public License"),
]
RESTRICTED = {"BUSL-1.1", "Elastic-2.0", "SSPL-1.0"}


def classify(text: str) -> str | None:
    for spdx, pat in SIGS:
        if re.search(pat, text, re.I | re.S):
            return spdx
    return None


RETRY_STATUS = {0, 403, 408, 429, 500, 502, 503, 504}
RATE_LIMITED = {403, 429}


def _http_once(url: str, method: str = "GET", limit: int = 400_000) -> tuple[int, str, str]:
    req = urllib.request.Request(url, headers=UA, method=method)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.geturl(), r.read(limit).decode(errors="replace") if method == "GET" else ""
    except urllib.error.HTTPError as e:
        return e.code, url, ""
    except Exception as e:  # noqa: BLE001
        return 0, url, f"{type(e).__name__}: {e}"


def http(url: str, method: str = "GET", limit: int = 400_000, attempts: int = 3) -> tuple[int, str, str]:
    """Fetch with bounded retries.

    Transient/forge-throttling statuses (429, 403, 5xx, transport errors) are retried with backoff.
    A throttled forge must never be recorded as an unavailable project.
    """
    last = (0, url, "")
    for i in range(attempts):
        st, final, body = _http_once(url, method, limit)
        if st not in RETRY_STATUS:
            return st, final, body
        last = (st, final, body)
        if i < attempts - 1:
            time.sleep(1.5 * (i + 1))
    return last


def ls_remote(url: str) -> tuple[str | None, str | None, str | None]:
    try:
        p = subprocess.run(["git", "ls-remote", "--symref", url, "HEAD"], capture_output=True, text=True, timeout=60,
                           env={"GIT_TERMINAL_PROMPT": "0", "PATH": "/usr/bin:/bin:/usr/local/bin"})
    except subprocess.TimeoutExpired:
        return None, None, "ls-remote timeout"
    if p.returncode != 0:
        return None, None, p.stderr.strip()[:300]
    branch = commit = None
    for line in p.stdout.splitlines():
        if line.startswith("ref:"):
            branch = line.split()[1].removeprefix("refs/heads/")
        elif line.endswith("\tHEAD"):
            commit = line.split()[0]
    return branch, commit, None


def raw_base(host: str, owner: str, repo: str, commit: str) -> str | None:
    if host == "github.com":
        return f"https://raw.githubusercontent.com/{owner}/{repo}/{commit}/"
    if host == "codeberg.org":
        return f"https://codeberg.org/{owner}/{repo}/raw/commit/{commit}/"
    if host == "gitlab.com":
        return f"https://gitlab.com/{owner}/{repo}/-/raw/{commit}/"
    return None


def validate(rec: dict) -> dict:
    r = {"id": rec["id"], "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "issues": []}
    if rec["vcs"] != "git":
        st, final, _ = http(rec["original_url"], "HEAD")
        r.update(reachable=200 <= st < 400, http_status=st, repo_status="not_a_git_repository_url",
                 license_status="needs_review")
        r["issues"].append("URL is a project homepage, not a repository; upstream source location must be resolved manually")
        return r
    st, final, body = http(rec["canonical_url"])
    r["http_status"] = st
    r["rate_limited"] = st in RATE_LIMITED
    r["reachable"] = st == 200
    host = rec["host"]
    owner, repo = rec["owner"], rec["repo"]
    if st == 200 and host == "github.com":
        m = re.match(r"https://github\.com/([^/]+)/([^/?#]+)", final)
        if m and f"{m.group(1)}/{m.group(2)}".lower() != f"{owner}/{repo}".lower():
            r["renamed_to"] = f"github.com/{m.group(1)}/{m.group(2)}"
            owner, repo = m.group(1), m.group(2)
            r["issues"].append(f"repository moved/renamed to {r['renamed_to']}")
    r["resolved_url"] = f"https://{host}/{owner}/{repo}"
    r["archived"] = bool(re.search(r"This repository has been archived|archived by the owner|This project is archived", body))
    branch, commit, err = ls_remote(r["resolved_url"] + ".git")
    r.update(default_branch=branch, head_commit=commit)
    if commit:
        # a successful git handshake proves the repository exists even when its web page is throttled
        r["reachable"] = True
    if err:
        r["issues"].append(f"git ls-remote failed: {err}")
    if not r["reachable"] and not commit:
        if st in RATE_LIMITED:
            r["repo_status"] = "rate_limited"
            r["license_status"] = "deferred"
            r["issues"].append(f"forge answered HTTP {st} after retries: throttled/blocked, NOT proven unavailable")
            return r
        r["repo_status"] = "unavailable"
        r["license_status"] = "unknown"
        return r
    r["repo_status"] = "archived" if r["archived"] else "active"
    base = raw_base(host, owner, repo, commit) if commit else None
    found = []
    if base:
        for name in LICENSE_FILES:
            s, _, txt = http(base + name, limit=120_000)
            if s == 200 and txt.strip():
                found.append({"file": name, "spdx": classify(txt)})
                if len(found) >= 3:
                    break
    r["license_files"] = found
    spdx = sorted({f["spdx"] for f in found if f["spdx"]})
    r["license_spdx"] = spdx
    if not found:
        r["license_status"] = "no_license_file"
        r["issues"].append("no LICENSE/COPYING file at repository root: NOT confirmed open source")
    elif not spdx:
        r["license_status"] = "unrecognized"
        r["issues"].append("license file present but text not matched to a known SPDX license; manual review")
    elif RESTRICTED & set(spdx):
        r["license_status"] = "restricted"
        r["issues"].append(f"source-available / restricted license: {spdx}")
    else:
        r["license_status"] = "verified"
    return r


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--retry-failed", action="store_true")
    a = ap.parse_args()
    index = json.loads((IDX / "source_index.json").read_text())
    done = {}
    if OUT.exists():
        for line in OUT.read_text().splitlines():
            if line.strip():
                d = json.loads(line)
                done[d["id"]] = d
    retryable = {"unavailable", "rate_limited"}

    def needs_retry(prev: dict) -> bool:
        # records written before the rate-limit fix carry reachable=false with a throttling status
        return (
            prev.get("repo_status") in retryable
            or prev.get("http_status") in RATE_LIMITED
            or prev.get("reachable") is False
        )

    todo = [
        r for r in index
        if r["id"] not in done or (a.retry_failed and needs_retry(done[r["id"]]))
    ]
    if a.limit:
        todo = todo[: a.limit]
    with OUT.open("a") as f, cf.ThreadPoolExecutor(a.workers) as ex:
        for res in ex.map(validate, todo):
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
            f.flush()
    print(json.dumps({"validated_now": len(todo), "total_records": len(index)}))


if __name__ == "__main__":
    main()
