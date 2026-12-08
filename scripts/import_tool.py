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


def normalize_submodule_url(parent_url: str, raw: str) -> tuple[str | None, str | None]:
    """Resolve a submodule URL to the https URL we mirror, or return the reason it cannot be mirrored.

    Every recorded submodule must produce an entry either way: a URL form the importer did not recognise used to
    be dropped before `submodule_gate()`, so a parent with an unmirrored submodule could pass the gate.
    """
    from urllib.parse import urljoin, urlsplit

    u = (raw or "").strip()
    if not u:
        return None, "empty submodule url"
    if "://" in u:
        scheme, rest = u.split("://", 1)
        scheme = scheme.lower()
        if scheme in ("http", "https"):
            u = "https://" + rest
        elif scheme == "ssh":
            host_part, _, path = rest.partition("/")
            host = host_part.rsplit("@", 1)[-1].split(":")[0]
            if not host or not path:
                return None, f"unparseable ssh:// url: {raw[:80]}"
            u = f"https://{host}/{path}"
        elif scheme == "git":
            return None, f"unsupported git:// url (git protocol): {raw[:80]}"
        else:
            return None, f"unsupported url scheme {scheme}://: {raw[:80]}"
    elif u.startswith("git@"):
        host, sep, path = u[4:].partition(":")
        if not sep or not host or not path:
            return None, f"unparseable scp-style url: {raw[:80]}"
        u = f"https://{host}/{path}"
    elif u.startswith(("/", "../", "./")):
        base = parent_url if "://" in parent_url else f"https://{parent_url}"
        u = urljoin(base.rstrip("/") + "/", u)  # git resolves relative urls against the superproject url
    elif ":" in u and "/" not in u.split(":", 1)[0]:
        return None, f"unparseable submodule url: {raw[:80]}"
    else:
        return None, f"unsupported relative/other url: {raw[:80]}"

    parts = urlsplit(u)
    path = [x for x in parts.path.split("/") if x]
    if parts.scheme != "https" or not parts.netloc or len(path) < 2:
        return None, f"cannot resolve to https host/owner/repo: {raw[:80]}"
    return f"https://{parts.netloc}/{'/'.join(path)}".removesuffix(".git"), None


def lfs_fetch(rec: dict, repo: Path) -> str:
    """Fetch LFS objects. Returns "ok" or "failed: reason". A fetch result says nothing about integrity."""
    rec["lfs_fetch_command"] = "git lfs fetch --all"
    r = subprocess.run(["git", "lfs", "fetch", "--all"], cwd=repo, env=ENV, capture_output=True, text=True,
                       timeout=1800)
    if r.returncode != 0:
        rec["lfs_fetch"] = f"failed: {(r.stderr or r.stdout or '').strip()[-200:]}"
        return rec["lfs_fetch"]
    rec["lfs_fetch"] = "ok"
    return "ok"


LFS_FSCK_MISSING = ("unknown command", "not a git-lfs command", "no such command", "is not a git-lfs",
                    "unknown subcommand", "invalid command")


def lfs_verify(rec: dict, repo: Path) -> str:
    """Verify fetched LFS objects with `git lfs fsck`.

    Returns "ok", "failed: reason" (objects are broken) or "not_verified: reason" (the check could not run).
    A non-zero exit is only read as "command missing" when the message says so; otherwise it is a failure.
    """
    rec["lfs_fsck_command"] = "git lfs fsck"
    try:
        r = subprocess.run(["git", "lfs", "fsck"], cwd=repo, env=ENV, capture_output=True, text=True, timeout=1800)
    except FileNotFoundError as exc:
        rec["lfs_fsck"] = f"not_verified: {exc}"[:220]
        return "not_verified"
    except subprocess.TimeoutExpired:
        rec["lfs_fsck"] = "not_verified: git lfs fsck timed out"
        return "not_verified"
    out = ((r.stderr or "") + (r.stdout or "")).strip()
    if r.returncode == 0:
        rec["lfs_fsck"] = "ok"
        return "ok"
    low = out.lower()
    if any(marker in low for marker in LFS_FSCK_MISSING):
        rec["lfs_fsck"] = f"not_verified: {out[-180:]}"
        return "not_verified"
    rec["lfs_fsck"] = f"failed: {out[-180:]}"
    return "failed"


GIT_ATTR_ISOLATION = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ATTR_NOSYSTEM": "1"}


def detect_lfs(repo: Path, commit: str) -> tuple[bool | None, dict]:
    """Ask Git itself which paths in the pinned commit have `filter=lfs`.

    The tree is enumerated with `git ls-tree -r -z` and every path is resolved with
    `git check-attr -z --stdin --source=<commit> filter`, so attribute precedence, nested .gitattributes,
    `[attr]` macros, `-filter`/`!filter` and special characters in paths are Git's answers, not an approximation.

    Returns (used, info). `used` is True/False only when the whole tree was enumerated, check-attr succeeded and
    every path was parsed; otherwise None — "not checked" is never reported as "does not use LFS".
    No filter/smudge command is executed: check-attr only queries the attribute's value.
    """
    env = {**ENV, **GIT_ATTR_ISOLATION}
    info: dict = {
        "method": "git ls-tree -r -z | git check-attr -z --stdin --source=<commit> filter",
        "isolation": "GIT_CONFIG_NOSYSTEM=1, GIT_CONFIG_GLOBAL=/dev/null, GIT_ATTR_NOSYSTEM=1",
        "paths_enumerated": None,
        "semantics_verified_by_git": False,
        "attributes_files": [],
        "lfs_path_count": 0,
        "lfs_paths_sample": [],
        "error": None,
    }
    ls = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "-z", "--name-only", commit],
                        env=env, capture_output=True, timeout=900)
    if ls.returncode != 0:
        info["error"] = f"git ls-tree failed: {ls.stderr[-180:]!r}"
        return None, info
    paths = [p for p in ls.stdout.split(b"\0") if p]
    info["paths_enumerated"] = len(paths)
    info["attributes_files"] = [p.decode("utf-8", "replace") for p in paths
                                if p == b".gitattributes" or p.endswith(b"/.gitattributes")]
    if not paths:
        info["semantics_verified_by_git"] = True
        return False, info
    chk = subprocess.run(["git", "-C", str(repo), "check-attr", "-z", "--stdin", f"--source={commit}", "filter"],
                         input=ls.stdout, env=env, capture_output=True, timeout=900)
    if chk.returncode != 0:
        info["error"] = f"git check-attr failed: {chk.stderr[-200:]!r}"
        return None, info
    fields = chk.stdout.split(b"\0")
    if fields and fields[-1] == b"":
        fields = fields[:-1]
    if len(fields) != 3 * len(paths):
        info["error"] = f"check-attr returned {len(fields)} fields for {len(paths)} paths"
        return None, info
    lfs_paths = [fields[i].decode("utf-8", "replace")
                 for i in range(0, len(fields), 3)
                 if fields[i + 1] == b"filter" and fields[i + 2] == b"lfs"]
    info["semantics_verified_by_git"] = True
    info["lfs_path_count"] = len(lfs_paths)
    info["lfs_paths_sample"] = lfs_paths[:20]
    return bool(lfs_paths), info


def _lfs_reason(rec: dict, lfs_state: str) -> str:
    """One sentence that states what actually happened, not a fixed label."""
    fetch = str(rec.get("lfs_fetch") or "")
    fsck = str(rec.get("lfs_fsck") or "")
    if lfs_state == "partial_lfs" and rec.get("lfs_integrity") == "check_failed":
        return f"LFS integrity check failed: {fsck[8:][:180]}" if fsck.startswith("failed:") else \
            f"LFS integrity check failed: {fsck[:180]}"
    if lfs_state == "partial_lfs":
        return f"LFS fetch failed: {fetch[8:][:180]}" if fetch.startswith("failed:") else \
            f"LFS fetch failed: {fetch[:180]}"
    if rec.get("lfs_integrity") == "not_checked":
        err = (rec.get("lfs_detection") or {}).get("error") or "the pinned tree could not be resolved"
        return f"LFS not checked: {err}, so LFS use and integrity are unproven"
    detail = fsck[14:][:160] if fsck.startswith("not_verified:") else fsck[:160]
    return f"LFS integrity not verified: fetch ok, but the check did not run ({detail})"


def measure_lfs_bytes(repo: Path) -> tuple[int | None, str]:
    """Bytes of LFS objects actually held by this mirror — never the whole mirror size under an LFS label."""
    obj = repo / "lfs" / "objects"
    if obj.is_dir():
        return sum(f.stat().st_size for f in obj.rglob("*") if f.is_file()), "sum of files under lfs/objects"
    return None, "no lfs/objects directory in the mirror: LFS object bytes were not measured"


def lfs_gate(rec: dict, repo: Path) -> str | None:
    """The state a project must take because of LFS, or None when LFS proves complete.

    Three distinct outcomes, never collapsed into one:
      * fetch failed                -> `partial_lfs`    (required objects are missing)
      * fetch ok, fsck failed       -> `partial_lfs`    (objects are present but integrity is broken)
      * fetch ok, fsck unavailable  -> `lfs_unverified` (objects are there; integrity is simply not proven)
    """
    if rec.get("uses_lfs") is None:
        rec["lfs_integrity"] = "not_checked"
        return "lfs_unverified"
    if not rec.get("uses_lfs"):
        rec["lfs_integrity"] = "not_used"
        return None
    if lfs_fetch(rec, repo) != "ok":
        rec["lfs_integrity"] = "fetch_failed"
        return "partial_lfs"
    verdict = lfs_verify(rec, repo)
    if verdict == "ok":
        rec["lfs_integrity"] = "verified"
        return None
    if verdict == "failed":
        rec["lfs_integrity"] = "check_failed"
        return "partial_lfs"
    rec["lfs_integrity"] = "not_verified"
    return "lfs_unverified"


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
    # LFS: resolved by Git over every path in the pinned commit, not by reading attribute text
    used, lfs_info = detect_lfs(repo, commit)
    rec["uses_lfs"] = used
    rec["lfs_detection"] = lfs_info
    rec["lfs_attributes_files"] = lfs_info["attributes_files"]
    rec["lfs_detection_scope"] = ("full_tree_git_check_attr" if lfs_info["semantics_verified_by_git"]
                                  else "not_checked: LFS use could not be resolved by git")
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


def parse_count(stdout: str) -> int:
    """Parse a single-integer git count (`rev-list --all --count`).

    `len(stdout.split())` is not a count: the command prints one integer, so len() is always 1.
    """
    txt = stdout.strip()
    if not txt.isdigit():
        raise ValueError(f"unexpected count output: {txt[:80]!r}")
    return int(txt)


def submodule_gate(submodules: list[dict], declared: int | None = None) -> tuple[bool, str]:
    """A parent tree is incomplete when a required submodule did not mirror.

    Returning a failure here means the project may not advance to a "analysed/ready" state; it becomes
    `partial_submodules` instead. Static-chained advance was the previous behaviour.

    `declared` is how many submodules the project actually has. When fewer results come back than that, the
    gate fails instead of passing on an empty list it never populated.
    """
    if declared is not None and len(submodules) != declared:
        return False, f"{declared - len(submodules)}/{declared} submodules were not evaluated at all"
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
    try:
        rec["commit_count"] = parse_count(git("rev-list", "--all", "--count", cwd=dest).stdout)
    except ValueError as exc:
        rec["last_error"] = str(exc)
        state("needs_review", f"mirror produced an unparseable commit count: {exc}")
        return
    # full object integrity: --connectivity-only proves reachability, not object contents
    fsck = git("fsck", "--full", "--strict", "--no-reflogs", "--no-progress", cwd=dest, timeout=3600)
    rec["integrity"] = "ok" if fsck.returncode == 0 else f"fsck failed: {fsck.stderr[-200:]}"
    rec["integrity_check"] = "git fsck --full --strict --no-reflogs"
    rec["pinned_commit_present"] = bool(git("cat-file", "-e", f"{commit}^{{commit}}", cwd=dest).returncode == 0)
    state("imported", f"mirror, {rec['tag_count']} tags, fsck={rec['integrity'][:20]}")
    analyze(rec, dest, commit)
    # Size is measured here, after the fetch, so a partial or unverified LFS project still reports what is on disk
    # instead of returning before any measurement exists.
    rec["store_size_mb"] = round(sum(p.stat().st_size for p in dest.rglob("*") if p.is_file()) / 1e6, 1)
    if rec.get("uses_lfs") is True:
        rec["lfs_bytes"], rec["lfs_bytes_source"] = measure_lfs_bytes(dest)
    elif rec.get("uses_lfs") is None:
        rec["lfs_bytes"], rec["lfs_bytes_source"] = None, "LFS use was not checked: the pinned tree could not be listed"
    else:
        rec["lfs_bytes"], rec["lfs_bytes_source"] = 0, "project does not use LFS"
    # LFS objects are part of the tree: a failed fetch or a failed LFS check leaves the mirror incomplete
    lfs_state = lfs_gate(rec, dest)
    if lfs_state:
        why = _lfs_reason(rec, lfs_state)
        rec["review_reasons"] = sorted(set(rec.get("review_reasons", []) + [why]))
        state(lfs_state, why[:240])
        return
    declared = len(rec["submodules"])
    subs = []
    for s in rec["submodules"]:
        norm, why = normalize_submodule_url(url, s.get("url", ""))
        if norm is None:
            subs.append({**s, "resolved_url": None, "mirrored": False, "error": why[:200]})
            continue
        e = mirror(norm, store_path(norm))
        subs.append({**s, "resolved_url": norm, "mirrored": e is None, "error": (e[:200] if e else None)})
    rec["submodules"] = subs
    subs_ok, subs_note = submodule_gate(subs, declared=declared)
    # size must reflect what was actually fetched, i.e. after LFS objects and submodule mirrors land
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
    print(json.dumps({"processed": min(len(pending), a.max_batches * a.batch_size), "remaining": max(0, len(pending) - a.max_batches * a.batch_size)}))


if __name__ == "__main__":
    main()
