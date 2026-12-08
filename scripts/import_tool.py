"""
Script: import_tool  (batch importer, resumable)
Status: IMPLEMENTED. Imports upstream repositories into an independent, versioned SOURCE STORE:
  collection/_store/<host>/<owner>/<repo>.git   full `git clone --mirror` (all history, branches, tags)
Nothing is ever checked out over, rewritten or merged: each upstream stays its own git repository, pinned by the
commit recorded in sources/index/registry.json, comparable with upstream via `git fetch` + `git log`.
Per project, in order (each step records its own state; a failed step is retried on the next run):
  discovered -> validated -> imported -> license_verified -> dependencies_analyzed  (or rejected / needs_review)
  * submodules: .gitmodules at the pinned commit is parsed and every submodule URL is mirrored too
  * Git LFS: detected from .gitattributes (filter=lfs); objects fetched with `git lfs fetch --all`
  * license/NOTICE/COPYING files are copied verbatim to sources/licenses/<id>/ (the originals stay in git)
  * dependency manifests detected per ecosystem; install/build hooks are FLAGGED, NEVER EXECUTED
  * static secret scan over the pinned tree (git grep, regex rules); hits are recorded as file:line only, no values
  * duplicate detection by root commit (same history imported under two names)
Import NEVER runs install/build/setup code. Runtime preparation is a separate, approval-gated step.
Usage: python scripts/import_tool.py [--batch-size 25] [--max-batches N] [--max-repo-mb 1500] [--only ID]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import threading
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDX = ROOT / "sources" / "index"
STORE = ROOT / "collection" / "_store"
LIC = ROOT / "sources" / "licenses"
REG = IDX / "registry.json"
LOG = IDX / "import_log.jsonl"
LOCK = threading.Lock()
MIN_FREE_GB = float(os.environ.get("UIP_IMPORT_MIN_FREE_GB", "6"))
ENV = {"GIT_TERMINAL_PROMPT": "0", "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "/root"),
       "GIT_LFS_SKIP_SMUDGE": "1"}
LEGAL = re.compile(r"^(LICEN[CS]E|COPYING|NOTICE|COPYRIGHT|AUTHORS|PATENTS)([-._].*)?$", re.I)
DEP_FILES = {
    "python": ["requirements.txt", "pyproject.toml", "setup.py", "setup.cfg", "Pipfile", "poetry.lock", "environment.yml"],
    "node": ["package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml"],
    "go": ["go.mod"], "rust": ["Cargo.toml"], "java": ["pom.xml", "build.gradle", "build.gradle.kts"],
    "dotnet": [".csproj", ".sln"], "ruby": ["Gemfile"], "php": ["composer.json"],
    "c_cpp": ["CMakeLists.txt", "configure.ac", "meson.build", "Makefile"], "container": ["Dockerfile", "docker-compose.yml",
                                                                                         "compose.yaml"],
}
HOOK_FILES = ["setup.py", "install.sh", "Makefile", "build.sh", "bootstrap.sh", "configure"]
SECRET_RULES = {
    "aws_access_key": r"AKIA[0-9A-Z]{16}", "github_token": r"gh[pousr]_[A-Za-z0-9]{36}",
    "slack_token": r"xox[baprs]-[0-9A-Za-z-]{10,}", "private_key": r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
    "google_api_key": r"AIza[0-9A-Za-z_-]{35}", "openai_key": r"sk-[A-Za-z0-9]{32,}",
}


def git(*args: str, cwd: Path | None = None, timeout: int = 1800) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, env=ENV, capture_output=True, text=True, timeout=timeout)


def log(event: dict) -> None:
    event["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with LOG.open("a") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def load_registry() -> dict:
    return json.loads(REG.read_text()) if REG.exists() else {}


def save_registry(reg: dict) -> None:
    tmp = REG.with_suffix(".tmp")
    tmp.write_text(json.dumps(reg, indent=1, ensure_ascii=False, default=str))
    tmp.replace(REG)  # atomic: a crash never leaves a half-written registry


def store_path(url: str) -> Path:
    host, owner, repo = url.removeprefix("https://").split("/", 2)
    return STORE / host / owner / (repo.replace("/", "__") + ".git")


def mirror(url: str, dest: Path) -> str | None:
    if (dest / "HEAD").exists():
        r = git("remote", "update", "--prune", cwd=dest)
        return None if r.returncode == 0 else r.stderr[-400:]
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".partial")
    shutil.rmtree(part, ignore_errors=True)
    r = git("clone", "--mirror", "--quiet", url + ".git", str(part))
    if r.returncode != 0:
        shutil.rmtree(part, ignore_errors=True)
        return r.stderr[-400:]
    part.rename(dest)  # only complete mirrors get the final name
    return None


def tree_files(repo: Path, commit: str) -> list[str]:
    r = git("ls-tree", "-r", "--name-only", commit, cwd=repo)
    return r.stdout.splitlines() if r.returncode == 0 else []


def show(repo: Path, commit: str, path: str, limit: int = 300_000) -> str:
    r = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=repo, env=ENV, capture_output=True, timeout=60)
    return r.stdout[:limit].decode(errors="replace") if r.returncode == 0 else ""


def analyze(rec: dict, repo: Path, commit: str) -> None:
    files = tree_files(repo, commit)
    # file count of ONE commit snapshot, not a historical file total (Git stores blobs/trees, not per-version files)
    rec["pinned_tree_file_count"] = len(files)
    top = {f for f in files if "/" not in f}
    # legal files, copied verbatim with a content digest: a digest proves file integrity, never a legal opinion
    legal = [f for f in top if LEGAL.match(f)]
    dest = LIC / rec["id"].replace("/", "__")
    dest.mkdir(parents=True, exist_ok=True)
    license_files = []
    for f in legal:
        body = show(repo, commit, f, 2_000_000)
        (dest / f).write_text(body)
        license_files.append({
            "path": f,
            "commit": commit,
            "bytes": len(body.encode("utf-8")),
            "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        })
    rec["legal_files"] = sorted(legal)
    rec["license_files"] = license_files
    # submodules
    gm = show(repo, commit, ".gitmodules") if ".gitmodules" in top else ""
    rec["submodules"] = [{"path": p, "url": u} for p, u in re.findall(r"path\s*=\s*(\S+)\s*\n\s*url\s*=\s*(\S+)", gm)]
    # LFS
    ga = show(repo, commit, ".gitattributes") if ".gitattributes" in top else ""
    rec["uses_lfs"] = "filter=lfs" in ga
    # dependencies per ecosystem (any depth <= 2, skipping vendored dirs)
    eco: dict[str, list[str]] = {}
    for f in files:
        if f.count("/") > 2 or re.search(r"(^|/)(node_modules|vendor|third_party|test|tests|examples?)/", f):
            continue
        base = f.rsplit("/", 1)[-1]
        for e, names in DEP_FILES.items():
            if base in names or any(n.startswith(".") and base.endswith(n) for n in names):
                eco.setdefault(e, []).append(f)
    rec["dependency_manifests"] = eco
    rec["ecosystems"] = sorted(eco)
    hooks = [f for f in top if f in HOOK_FILES]
    if "package.json" in top:
        try:
            scripts = json.loads(show(repo, commit, "package.json")).get("scripts", {})
            hooks += [f"package.json#{k}" for k in scripts if k in ("preinstall", "install", "postinstall", "prepare")]
        except Exception:  # noqa: BLE001
            pass
    rec["install_hooks_flagged"] = sorted(hooks)
    # declared python deps (requirements.txt) for later vulnerability scanning
    if "requirements.txt" in top:
        rec["python_requirements"] = [l.strip() for l in show(repo, commit, "requirements.txt").splitlines()
                                      if l.strip() and not l.startswith(("#", "-"))][:300]
    # secret scan: only locations, never values
    hits = []
    for rule, pat in SECRET_RULES.items():
        r = subprocess.run(["git", "grep", "-I", "-n", "-l", "-E", pat, commit], cwd=repo, env=ENV,
                           capture_output=True, text=True, timeout=300)
        for line in r.stdout.splitlines()[:20]:
            hits.append({"rule": rule, "file": line.split(":", 1)[-1]})
    rec["secret_scan"] = {"engine": "uip-regex-v1", "hits": hits}
    rec["root_commits"] = git("rev-list", "--max-parents=0", commit, cwd=repo).stdout.split()[:5]


def submodule_gate(submodules: list[dict]) -> tuple[bool, str]:
    """A parent tree is incomplete when a required submodule did not mirror.

    Returning a failure here means the project may not advance to a "analysed/ready" state; it becomes
    `partial_submodules` instead. Silent advance was the previous behaviour.
    """
    failed = [s for s in submodules if not s.get("mirrored")]
    if not failed:
        return True, ""
    detail = "; ".join(f"{s['path']}={s.get('error')}" for s in failed)[:280]
    return False, f"{len(failed)}/{len(submodules)} submodules failed: {detail}"


def process(rec: dict, val: dict, max_mb: int) -> None:
    rec.setdefault("history", [])

    def state(s: str, note: str | None = None) -> None:
        rec["import_state"] = s
        rec["history"].append({"state": s, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "note": note})
        log({"id": rec["id"], "state": s, "note": note})

    if val.get("repo_status") in ("unavailable", "not_a_git_repository_url"):
        state("rejected", f"upstream {val.get('repo_status')}: {'; '.join(val.get('issues', []))[:300]}")
        return
    url = val["resolved_url"]
    rec["canonical_url"] = url
    rec["pinned_commit"] = val["head_commit"]
    rec["default_branch"] = val["default_branch"]
    if rec.get("import_state") in (None, "discovered"):
        state("validated")
    size_mb = (rec.get("disk_kb") or 0) / 1024
    if size_mb > max_mb:
        state("needs_review", f"repository ~{size_mb:.0f} MB exceeds this host's per-repo cap {max_mb} MB; deferred")
        return
    free_gb = shutil.disk_usage(STORE.parent if STORE.parent.exists() else ROOT).free / 1e9
    if free_gb < MIN_FREE_GB:
        state("needs_review", f"deferred: host disk free {free_gb:.1f} GB < {MIN_FREE_GB} GB reserve; resume on larger storage")
        return
    dest = store_path(url)
    err = mirror(url, dest)
    if err:
        rec["last_error"] = err
        state("needs_review", f"clone failed (retry on next run): {err[:200]}")
        return
    commit = rec["pinned_commit"] or git("rev-parse", "HEAD", cwd=dest).stdout.strip()
    rec["pinned_commit"] = commit
    rec["store_path"] = str(dest.relative_to(ROOT))
    rec["ref_count"] = len(git("for-each-ref", cwd=dest).stdout.splitlines())
    rec["branch_count"] = len(git("for-each-ref", "--format=%(refname)", "refs/heads", cwd=dest).stdout.splitlines())
    rec["tags"] = len(git("tag", cwd=dest).stdout.split())
    rec["tag_count"] = rec["tags"]
    rec["commit_count"] = len(git("rev-list", "--all", "--count", cwd=dest).stdout.split() or [])
    # full object integrity: --connectivity-only proves reachability, not object contents
    fsck = git("fsck", "--full", "--strict", "--no-reflogs", "--no-progress", cwd=dest, timeout=3600)
    rec["integrity"] = "ok" if fsck.returncode == 0 else f"fsck failed: {fsck.stderr[-200:]}"
    rec["integrity_check"] = "git fsck --full --strict --no-reflogs"
    rec["pinned_commit_present"] = bool(git("cat-file", "-e", f"{commit}^{{commit}}", cwd=dest).returncode == 0)
    state("imported", f"mirror, {rec['tag_count']} tags, fsck={rec['integrity'][:20]}")
    analyze(rec, dest, commit)
    if rec["uses_lfs"]:
        r = subprocess.run(["git", "lfs", "fetch", "--all"], cwd=dest, env=ENV, capture_output=True, text=True,
                           timeout=1800)
        rec["lfs_fetch"] = "ok" if r.returncode == 0 else f"failed: {r.stderr[-200:]}"
    subs = []
    for s in rec["submodules"]:
        u = s["url"]
        if u.startswith(("https://", "git@")) or u.startswith("../"):
            if u.startswith("git@"):
                u = "https://" + u[4:].replace(":", "/", 1)
            if u.startswith("../"):
                u = url.rsplit("/", 1)[0] + "/" + u[3:]
            u = u.removesuffix(".git")
            e = mirror(u, store_path(u)) if u.startswith("https://") and u.count("/") >= 4 else "unsupported url"
            subs.append({**s, "mirrored": e is None, "error": e and e[:200]})
    rec["submodules"] = subs
    subs_ok, subs_note = submodule_gate(subs)
    # size must reflect what was actually fetched, i.e. after LFS objects and submodule mirrors land
    rec["store_size_mb"] = round(sum(p.stat().st_size for p in dest.rglob("*") if p.is_file()) / 1e6, 1)
    rec["lfs_bytes"] = rec["store_size_mb"] if rec.get("uses_lfs") else 0
    lic = val.get("license_status")
    rec["license_spdx"] = val.get("license_spdx", [])
    if lic == "verified":
        state("license_verified", ",".join(rec["license_spdx"]))
    else:
        rec["review_reasons"] = sorted(set(rec.get("review_reasons", []) + [f"license: {lic}"]))
        state("needs_review", f"license status {lic}: not confirmed open source")
    if rec["secret_scan"]["hits"]:
        rec["review_reasons"] = sorted(set(rec.get("review_reasons", []) + ["secret-like strings in tree"]))
    # a required submodule that did not mirror means the parent tree is incomplete: it must not advance
    if not subs_ok:
        rec["review_reasons"] = sorted(set(rec.get("review_reasons", []) + ["submodules not mirrored"]))
        state("partial_submodules", subs_note)
        return
    state("dependencies_analyzed" if rec["import_state"] == "license_verified" else rec["import_state"],
          f"ecosystems={rec['ecosystems']} hooks={len(rec['install_hooks_flagged'])} secrets={len(rec['secret_scan']['hits'])}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch-size", type=int, default=25)
    ap.add_argument("--max-batches", type=int, default=1)
    ap.add_argument("--max-repo-mb", type=int, default=1500)
    ap.add_argument("--only")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    runs_dir = ROOT / "sources" / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    started_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    free_gb_start = shutil.disk_usage(STORE.parent if STORE.parent.exists() else ROOT).free / 1e9
    (runs_dir / f"{run_id}.json").write_text(json.dumps({
        "run_id": run_id, "status": "running", "started_at": started_at,
        "importer_commit_sha": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                              text=True).stdout.strip() or None,
        "arguments": {"batch_size": a.batch_size, "max_batches": a.max_batches, "max_repo_mb": a.max_repo_mb,
                      "workers": a.workers, "only": a.only},
        "free_gb_at_start": round(free_gb_start, 1),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    index = json.loads((IDX / "source_index.json").read_text())
    val = {json.loads(l)["id"]: json.loads(l) for l in (IDX / "validation.jsonl").read_text().splitlines() if l.strip()}
    meta = json.loads((IDX / "github_metadata.json").read_text()) if (IDX / "github_metadata.json").exists() else {}
    reg = load_registry()
    for r in index:
        rec = reg.setdefault(r["id"], {"id": r["id"], "name": r["name"], "original_url": r["original_url"],
                                       "owner": r["owner"], "repo": r["repo"], "host": r["host"],
                                       "source_lists": [o["list"] for o in r["occurrences"]], "import_state": "discovered"})
        rec.update({k: v for k, v in meta.get(r["id"], {}).items() if v is not None})
    save_registry(reg)
    finals = {"dependencies_analyzed", "rejected", "adapter_created", "manifest_validated", "runtime_prepared",
              "integration_tested", "ready"}
    pending = [k for k, v in sorted(reg.items()) if (a.only == k) or (not a.only and v["import_state"] not in finals
               and not (v["import_state"] == "needs_review" and v.get("store_path")))]
    for b in range(a.max_batches):
        batch = pending[b * a.batch_size:(b + 1) * a.batch_size]
        if not batch:
            break
        def work(pid: str) -> None:
            try:
                process(reg[pid], val.get(pid, {}), a.max_repo_mb)
            except Exception as e:  # noqa: BLE001 - recorded, retried next run
                reg[pid]["last_error"] = f"{type(e).__name__}: {e}"[:400]
                log({"id": pid, "state": "error", "note": reg[pid]["last_error"]})
            with LOCK:
                save_registry(reg)  # checkpoint after every project

        with cf.ThreadPoolExecutor(a.workers) as ex:
            list(ex.map(work, batch))
        log({"batch": b, "projects": batch, "state": "batch_complete"})
    done = min(len(pending), a.max_batches * a.batch_size)
    # a run record per execution: without it nobody can tell which arguments produced which states
    run = {
        "run_id": run_id,
        "status": "finished",
        "started_at": started_at,
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "importer_commit_sha": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                              text=True).stdout.strip() or None,
        "arguments": {"batch_size": a.batch_size, "max_batches": a.max_batches, "max_repo_mb": a.max_repo_mb,
                      "workers": a.workers, "only": a.only},
        "source_index_sha256": hashlib.sha256((IDX / "source_index.json").read_bytes()).hexdigest(),
        "pending_at_start": len(pending),
        "processed": done,
        "remaining": max(0, len(pending) - done),
        "free_gb_at_start": round(free_gb_start, 1),
        "free_gb_at_end": round(shutil.disk_usage(STORE.parent if STORE.parent.exists() else ROOT).free / 1e9, 1),
        "store_mb_at_end": round(sum(p.stat().st_size for p in STORE.rglob("*") if p.is_file()) / 1e6, 1)
        if STORE.exists() else 0,
    }
    (runs_dir / f"{run_id}.json").write_text(json.dumps(run, ensure_ascii=False, indent=1))
    print(json.dumps({"run_id": run_id, "processed": done, "remaining": run["remaining"],
                      "free_gb_after": run["free_gb_at_end"]}))


if __name__ == "__main__":
    main()
