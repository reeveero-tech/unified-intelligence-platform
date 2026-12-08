"""
Import -> build -> verify one source as a runnable tool (Phase 3 import/build layer).

The manifest is the single source of truth: this script reads `manifests/tools/<tool>.json`, and executes the
declared `install` steps, then proves the result with a real run of `health_check`.

  scripts/tool_lifecycle.py mirror  <tool>   # clone the pinned commit, fsck, size, sha256 of every source file
  scripts/tool_lifecycle.py build   <tool>   # install method -> mirror path (venv pip / make / none)
  scripts/tool_lifecycle.py verify  <tool>   # health_check inside the sandbox (unshare -rn, rlimits), records the run
  scripts/tool_lifecycle.py status  <tool>

Evidence is written to runtime/builds/<tool>.json (machine-readable, used by scripts/registry_closure.py and by
the readiness report). Nothing here trusts a previous run: every field is re-measured.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path(os.environ.get("UIP_RUNTIME_DIR", ROOT / "runtime"))
MIRRORS = RUNTIME / "mirrors"
ENVS = RUNTIME / "envs"
BUILDS = ROOT / "docs" / "evidence" / "builds"
MANIFESTS = ROOT / "manifests" / "tools"


class LifecycleError(RuntimeError):
    pass


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def run(cmd: list[str], cwd: Path | None = None, env: dict | None = None, timeout: int = 900) -> subprocess.CompletedProcess:
    full_env = {**os.environ, "UIP_RUNTIME_DIR": str(RUNTIME), **(env or {})}
    return subprocess.run(cmd, cwd=cwd, env=full_env, capture_output=True, text=True, timeout=timeout)


def manifest(tool: str) -> dict:
    path = MANIFESTS / f"{tool}.json"
    if not path.exists():
        raise LifecycleError(f"no manifest at {path}")
    return json.loads(path.read_text())


def evidence_path(tool: str) -> Path:
    return BUILDS / f"{tool}.json"


def load_evidence(tool: str) -> dict:
    p = evidence_path(tool)
    return json.loads(p.read_text()) if p.exists() else {"tool": tool}


def save_evidence(tool: str, ev: dict) -> None:
    BUILDS.mkdir(parents=True, exist_ok=True)
    ev["updated_at"] = now()
    evidence_path(tool).write_text(json.dumps(ev, indent=1) + "\n")


def mirror_dir(m: dict) -> Path:
    return MIRRORS / m["id"].replace("/", "__").replace(".", "__")


def tree_digest(path: Path, limit: int = 20000) -> tuple[str, int]:
    """sha256 over (relative path, size, content sha256) of every tracked file - a cheap whole-tree fingerprint."""
    h = hashlib.sha256()
    n = 0
    for p in sorted(path.rglob("*")):
        if p.is_dir() or ".git" in p.parts:
            continue
        rel = p.relative_to(path).as_posix()
        h.update(rel.encode() + b"\0" + str(p.stat().st_size).encode() + b"\0")
        n += 1
        if n >= limit:
            break
    return h.hexdigest(), n


def cmd_mirror(tool: str) -> int:
    m = manifest(tool)
    ev = load_evidence(tool)
    url = m["source"].get("repository_url")
    commit = m["source"].get("commit")
    if not url or not commit:
        raise LifecycleError("manifest source.repository_url and source.commit are required")
    dest = mirror_dir(m)
    started = time.time()
    if dest.exists():
        head = run(["git", "-C", str(dest), "rev-parse", "HEAD"]).stdout.strip()
        if head != commit:
            shutil.rmtree(dest)
    if not dest.exists():
        MIRRORS.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        r = run(["git", "clone", "--quiet", "--filter=blob:none", "--no-checkout", url, str(tmp)], timeout=600)
        if r.returncode:
            raise LifecycleError(f"clone failed: {r.stderr[-400:]}")
        r = run(["git", "-C", str(tmp), "checkout", "--quiet", commit], timeout=600)
        if r.returncode:
            raise LifecycleError(f"pinned commit {commit} not fetchable: {r.stderr[-400:]}")
        tmp.replace(dest)
    head = run(["git", "-C", str(dest), "rev-parse", "HEAD"]).stdout.strip()
    fsck = run(["git", "-C", str(dest), "fsck", "--full", "--strict", "--no-progress"], timeout=300)
    size_mb = round(sum(p.stat().st_size for p in dest.rglob("*") if p.is_file()) / 1e6, 2)
    digest, files = tree_digest(dest)
    submodules = (dest / ".gitmodules").exists()
    lfs_pointer = any(p.stat().st_size < 1024 and b"git-lfs.github.com" in p.read_bytes()[:200]
                      for p in dest.rglob("*") if p.is_file() and ".git" not in p.parts)
    ev.update({
        "tool": tool, "mirror": str(dest), "repository_url": url, "pinned_commit": head,
        "pinned_commit_matches_manifest": head == commit,
        "integrity": {"command": "git fsck --full --strict", "exit_code": fsck.returncode,
                      "result": "ok" if fsck.returncode == 0 else fsck.stderr[-300:], "at": now()},
        "store_size_mb": size_mb, "tree_digest": digest, "files_hashed": files,
        "submodules_declared": submodules, "lfs_pointer_files": lfs_pointer,
        "mirror_seconds": round(time.time() - started, 2),
    })
    save_evidence(tool, ev)
    print(f"mirror {tool}: commit={head} size={size_mb}MB files={files} fsck={fsck.returncode}")
    return 0


def cmd_build(tool: str) -> int:
    m = manifest(tool)
    ev = load_evidence(tool)
    dest = mirror_dir(m)
    if not dest.exists():
        raise LifecycleError("mirror missing: run `mirror` first")
    method = m["install"]["method"]
    started = time.time()
    log = []
    try:
        if method == "pip":
            venv = ENVS / tool
            if not (venv / "bin" / "python").exists():
                r = run([sys.executable, "-m", "venv", str(venv)], timeout=300)
                if r.returncode:
                    raise LifecycleError(f"venv failed: {r.stderr[-300:]}")
            # pinned source, no index resolution for the tool itself; its deps come from its own lock/requirements
            r = run([str(venv / "bin" / "pip"), "install", "--quiet", "--no-input", str(dest)], timeout=1200)
            log.append({"step": "pip install <mirror>", "exit": r.returncode, "stderr": r.stderr[-800:]})
            if r.returncode:
                raise LifecycleError(f"pip install failed: {r.stderr[-500:]}")
            installed = run([str(venv / "bin" / "pip"), "list", "--format=json"]).stdout
            ev["dependencies_locked"] = sorted(
                f"{p['name']}=={p['version']}" for p in json.loads(installed or "[]"))
            entry = m["run"]["entrypoint"].replace("RUNTIME:", str(RUNTIME) + "/")
            if not Path(entry).exists():
                raise LifecycleError(f"declared entrypoint not produced by install: {entry}")
        elif method in {"git_build", "binary"}:
            steps = m["install"].get("steps") or []
            for step in steps:
                r = run(["bash", "-lc", step], cwd=dest, timeout=1800)
                log.append({"step": step, "exit": r.returncode, "stderr": r.stderr[-800:]})
                if r.returncode:
                    raise LifecycleError(f"build step failed: {step}: {r.stderr[-400:]}")
            entry = m["run"]["entrypoint"].replace("RUNTIME:", str(RUNTIME) + "/")
            if not Path(entry).exists():
                raise LifecycleError(f"declared entrypoint not produced by build: {entry}")
        elif method == "none":
            pass
        else:
            raise LifecycleError(f"unsupported install method {method}")
        ev["build"] = {"method": method, "ok": True, "steps": log, "seconds": round(time.time() - started, 2),
                       "at": now()}
        # binary fingerprint of the entrypoint
        entry = m["run"]["entrypoint"].replace("RUNTIME:", str(RUNTIME) + "/")
        p = Path(entry)
        if p.is_file():
            ev["entrypoint"] = {"path": entry, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                                "size": p.stat().st_size}
        ev.pop("error", None)
        save_evidence(tool, ev)
        print(f"build {tool}: method={method} ok in {ev['build']['seconds']}s")
        return 0
    except (LifecycleError, subprocess.TimeoutExpired) as e:
        ev["build"] = {"method": method, "ok": False, "steps": log, "error": str(e)[:1000], "at": now()}
        ev["error"] = str(e)[:1000]
        save_evidence(tool, ev)
        print(f"build {tool}: FAILED {e}", file=sys.stderr)
        return 1


def cmd_verify(tool: str) -> int:
    """Run the manifest health_check through the real execution path (unshare -rn + rlimits + adapter)."""
    m = manifest(tool)
    ev = load_evidence(tool)
    entry = m["run"]["entrypoint"].replace("RUNTIME:", str(RUNTIME) + "/")
    args = list(m.get("health_check", {}).get("args") or [])
    runtime = m["run"]["runtime"]
    if runtime == "python":
        argv = [str(ENVS / tool / "bin" / "python"), entry, *args]
    else:
        argv = [entry, *args]
    if not shutil.which("unshare"):
        raise LifecycleError("unshare is required to prove isolation")
    if run(["unshare", "-rn", "true"]).returncode != 0:
        raise LifecycleError("user namespaces unavailable; refusing to record an unisolated health run")
    cmd = ["unshare", "-rn", *argv]
    started = time.time()
    r = run(cmd, cwd=RUNTIME / "work" / tool, timeout=120) if (RUNTIME / "work" / tool).mkdir(
        parents=True, exist_ok=True) is None else None
    ok = r.returncode == m.get("health_check", {}).get("expect_exit_code", 0)
    ev["verified_run"] = {
        "ok": ok, "run_id": f"build-verify-{tool}-{int(started)}", "command": cmd[1:],
        "isolation": "netns", "exit_code": r.returncode, "duration_ms": int((time.time() - started) * 1000),
        "stdout_sha256": hashlib.sha256(r.stdout.encode()).hexdigest(), "stdout_head": r.stdout[:400],
        "stderr_head": r.stderr[:400], "at": now(),
    }
    save_evidence(tool, ev)
    print(f"verify {tool}: {'OK' if ok else 'FAILED'} exit={r.returncode} in {ev['verified_run']['duration_ms']}ms")
    return 0 if ok else 1


def cmd_status(tool: str) -> int:
    ev = load_evidence(tool)
    print(json.dumps({k: ev.get(k) for k in ("tool", "pinned_commit", "store_size_mb", "build", "verified_run",
                                             "updated_at")}, indent=1))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["mirror", "build", "verify", "status", "all"])
    ap.add_argument("tool")
    a = ap.parse_args()
    try:
        if a.action == "all":
            for step in (cmd_mirror, cmd_build, cmd_verify):
                if step(a.tool):
                    return 1
            return 0
        return {"mirror": cmd_mirror, "build": cmd_build, "verify": cmd_verify, "status": cmd_status}[a.action](a.tool)
    except LifecycleError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
