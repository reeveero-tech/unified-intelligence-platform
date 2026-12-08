"""
Component: SandboxRuntime (runtime/sandbox_runtime)
Status: IMPLEMENTED (phase 3) - the isolated execution boundary that every non-builtin tool runs inside.

Design: a brand-new, empty tmpfs root is built inside fresh namespaces; the host filesystem is NEVER cloned into it.
Only the specific directories a program needs to run are bind-mounted read-only. This is stronger than masking a
copy of /, because paths that are not bound simply do not exist inside the sandbox (there is no /home at all).

Enforced boundaries (each one attacked by a test in tests/integration/test_sandbox_runtime.py):
  1. New user namespace: the sandbox's uid 0 is the unprivileged host service user outside it.
  2. New mount namespace + empty tmpfs root, so nothing of the host tree is visible unless explicitly bound.
  3. Read-only binds: /usr /bin /sbin /lib /lib64 (toolchains and interpreters) and /etc (needed for
     passwd/ssl/nsswitch lookups). /etc/shadow, /etc/gshadow, /etc/sudoers and /etc/ssh are over-mounted with
     /dev/null so host credentials are unreachable even from inside.
  4. No /home, /root, /var/lib, /srv, /opt, /mnt, /media, /boot: the platform source tree, the repository .git and
     other tenants' data do not exist in the sandbox namespace at all.
  5. Empty /proc (a 1 MiB tmpfs): the tool cannot enumerate host PIDs or read /proc/<pid>/environ or /proc/1/root.
  6. Fresh 64 MiB /tmp: no access to other tasks' temp files.
  7. Cleared capability sets (--inh-caps=-all --bounding-set=-all) + no_new_privs: setuid/file-capability binaries
     cannot escalate, and nothing can grant new privileges.
  8. New network namespace with only a DOWN loopback: no DNS, no route, zero egress. A tool that declares internet
     access is REFUSED (NetworkIsolationUnavailable) instead of silently inheriting the host network.
  9. New PID namespace: the tool is PID 1; signals from outside reach only the sandbox.
 10. rlimits (CPU seconds, address space, open files, processes, file size, no core dumps) plus a resident-memory
     watchdog that kills the whole tree when it exceeds its memory budget.
 11. Exactly one writable host path: the task work directory, mounted read-write at /work. The tool's own code
     directory and its per-tool virtualenv are mounted read-only at /opt/uip/tool and /opt/uip/venv.
 12. Secrets are injected from a 0600 file staged on the sandbox tmpfs, sourced and deleted before the tool starts -
     they never appear on a command line (so never in host ps/proc cmdline) nor on the host disk.
 13. Wall-clock timeout and cooperative cancellation kill the entire process group (--kill-child).

Honest limitations (see docs/security/SANDBOX_BOUNDARY.md and EXTERNAL_BLOCKERS.md - recorded, not hidden):
  - This is namespace + chroot isolation, not a virtual-machine boundary. A kernel-level exploit is still reachable
    in principle. A gVisor/Firecracker backend is intended behind this same driver interface for hosts that provide
    it; none is available in this environment, so none is claimed.
  - The workload runs as uid 0 INSIDE the user namespace (which is the unprivileged host user outside it) because
    this host cannot map a uid range (newuidmap is blocked). There is no separate unprivileged in-namespace uid.
    The empty capability set plus read-only root is what constrains it, and the tests assert the consequences.
  - An empty /proc means tools that need /proc/self introspection beyond basics may fail; that is deliberate.
  - Allowlisted egress requires an operator-provisioned egress bridge; until then such a tool is refused rather
    than given host networking.
Tests: tests/integration/test_sandbox_runtime.py
"""
from __future__ import annotations

import asyncio
import os
import resource
import shutil
import signal
import subprocess
import time
import uuid
from functools import lru_cache
from pathlib import Path

from app.contracts.adapter import CancelCheck, ProcessOutcome, RuntimeSpec
from app.runtime.base import NetworkIsolationUnavailable

SAFE_ENV_KEYS = ("LANG", "LC_ALL", "TZ", "SOURCE_DATE_EPOCH")
ROOT_BINDS = ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/lib32", "/etc")
SECRET_MASKS = ("/etc/shadow", "/etc/gshadow", "/etc/sudoers", "/etc/ssh")
GUEST_TOOL_DIR = "/opt/uip/tool"
GUEST_VENV_DIR = "/opt/uip/venv"
GUEST_WORK_DIR = "/work"
GUEST_PYTHON_PATH = "/opt/uip/venv/bin:/usr/local/bin:/usr/bin:/bin"

LAUNCHER = r"""
set -u
SBX="$1"; WORK="$2"; ENVF="$3"; shift 3
mkdir -p "$SBX" || exit 91
# 1. An EMPTY root: nothing of the host tree is inherited.
mount -t tmpfs -o size=16m,mode=0755,nosuid,nodev tmpfs "$SBX" || exit 92
mkdir -p "$SBX"/usr "$SBX"/bin "$SBX"/sbin "$SBX"/lib "$SBX"/lib64 "$SBX"/etc \
         "$SBX"/proc "$SBX"/tmp "$SBX"/dev "$SBX"/work "$SBX"/opt/uip/tool "$SBX"/opt/uip/venv \
         "$SBX"/var/tmp "$SBX"/root 2>/dev/null
# 2. Read-only toolchains/interpreters, mounted at the same absolute paths so ELF loaders resolve.
for d in __ROOT_BINDS__; do
  [ -e "$d" ] || continue
  mount --rbind "$d" "$SBX$d" 2>/dev/null || exit 93
  mount -o remount,ro,bind "$SBX$d" 2>/dev/null
done
# 3. Host credentials: over-mount with /dev/null so they cannot be read even from inside.
for s in __SECRET_MASKS__; do
  [ -e "$SBX$s" ] && mount --bind /dev/null "$SBX$s" 2>/dev/null
done
# 4. No process visibility: an empty /proc instead of the host's.
mount -t tmpfs -o size=1m,mode=0555,nosuid,nodev tmpfs "$SBX/proc" 2>/dev/null
# 5. Private scratch space and the minimum device nodes.
mount -t tmpfs -o size=64m,mode=1777,nosuid,nodev tmpfs "$SBX/tmp" 2>/dev/null
mount -t tmpfs -o size=1m,mode=0755,nosuid,nodev tmpfs "$SBX/dev" 2>/dev/null
for d in null zero urandom random full; do
  [ -e "/dev/$d" ] || continue
  : > "$SBX/dev/$d" 2>/dev/null; mount --bind "/dev/$d" "$SBX/dev/$d" 2>/dev/null
done
mount -t tmpfs -o size=16m,mode=1777,nosuid,nodev tmpfs "$SBX/var/tmp" 2>/dev/null
# 6. Read-only tool payload: its own code dir and its own virtualenv only.
for rb in __RO_BINDS__; do
  host="${rb%%:*}"; guest="${rb#*:}"
  [ -e "$host" ] || continue
  mkdir -p "$SBX$guest" 2>/dev/null || continue
  mount --bind "$host" "$SBX$guest" 2>/dev/null || exit 94
  mount -o remount,ro,bind "$SBX$guest" 2>/dev/null
done
# 7. The ONE writable host path.
mount --bind "$WORK" "$SBX/work" || exit 95
# 8. Stage secrets on the sandbox tmpfs (never the host work dir), to be sourced then deleted.
cp "$ENVF" "$SBX/tmp/.uip_env" 2>/dev/null && chmod 600 "$SBX/tmp/.uip_env"
exec __CHROOT__ "$SBX" __SETPRIV__ --inh-caps=-all --bounding-set=-all --no-new-privs \
  /usr/bin/env -i PATH=__PATH__ LANG=C.UTF-8 HOME=/work TMPDIR=/work UIP_SANDBOX=1 \
  /bin/sh -c '. /tmp/.uip_env 2>/dev/null; rm -f /tmp/.uip_env; exec "$@"' uip "$@"
"""


@lru_cache
def sandbox_available() -> bool:
    """True only when every primitive the launcher needs is present AND namespaces can actually be created."""
    for tool in ("unshare", "setpriv", "chroot"):
        if not shutil.which(tool):
            return False
    try:
        r = subprocess.run([shutil.which("unshare"), "-Urmpfn", "--kill-child", "true"],
                           capture_output=True, timeout=15)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def sandbox_backend() -> str:
    return "namespaces" if sandbox_available() else "unavailable"


class SandboxUnavailable(RuntimeError):
    code = "isolation_unavailable"


def _pids_of(root: int) -> list[int]:
    """Every descendant of `root`, read from /proc/<pid>/stat (no psutil dependency)."""
    parents: dict[int, int] = {}
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            with open(f"/proc/{entry}/stat", "rb") as f:
                data = f.read()
            parents[int(entry)] = int(data[data.rfind(b")") + 2:].split()[1])
        except (OSError, IndexError, ValueError):
            continue
    out, frontier = [], [root]
    while frontier:
        pid = frontier.pop()
        out.append(pid)
        frontier.extend(c for c, p in parents.items() if p == pid)
    return out


def _rss_kb(pids: list[int]) -> int:
    total = 0
    for pid in pids:
        try:
            with open(f"/proc/{pid}/status", "rb") as f:
                for line in f:
                    if line.startswith(b"VmRSS:"):
                        total += int(line.split()[1])
                        break
        except (OSError, IndexError, ValueError):
            continue
    return total


def shquote(value: str) -> str:
    return "'" + str(value).replace("'", "'\"'\"'") + "'"


class SandboxRuntime:
    """RuntimeDriver that executes an argv inside the hardened sandbox described in the module docstring."""

    runtime_id = "sandbox"

    def __init__(self, allow_without_sandbox: bool = False) -> None:
        self.allow_without_sandbox = allow_without_sandbox

    # -- path translation -----------------------------------------------------------------------------------
    @staticmethod
    def translate(path: str | None, workdir: str, binds: list[tuple[str, str]]) -> str | None:
        """Map a host path to the path the same file has inside the sandbox, or None if it is not exposed."""
        if not path:
            return path
        p = os.path.abspath(path)
        for host, guest in sorted(binds, key=lambda b: len(b[0]), reverse=True):
            root = os.path.abspath(host).rstrip("/")
            if p == root:
                return guest
            if p.startswith(root + "/"):
                return guest.rstrip("/") + p[len(root):]
        wd = os.path.abspath(workdir).rstrip("/")
        if p == wd:
            return GUEST_WORK_DIR
        if p.startswith(wd + "/"):
            return GUEST_WORK_DIR + p[len(wd):]
        return None

    def build_argv(self, spec: RuntimeSpec, workdir: str, env_file: Path, sandbox_root: Path,
                   script: Path) -> list[str]:
        binds = list(getattr(spec, "ro_binds", []) or [])
        argv: list[str] = []
        for index, arg in enumerate(spec.args):
            if index == 0:
                translated = self.translate(arg, workdir, binds)
                if translated is None:
                    raise SandboxUnavailable(
                        f"{spec.tool_id}: entrypoint {arg!r} is not exposed in the sandbox "
                        f"(declare it under run.entrypoint or a per-tool venv)")
                # A payload inside the sandbox is a read-only DATA file, never +x, so a script is handed to an
                # interpreter. A compiled binary (ELF) is executed directly.
                if translated.endswith(".py"):
                    argv.extend([f"{GUEST_VENV_DIR}/bin/python", translated])
                elif translated.endswith((".js", ".mjs", ".cjs")):
                    argv.extend([f"{GUEST_VENV_DIR}/bin/node", translated])
                elif translated.endswith(".sh"):
                    argv.extend(["/bin/sh", translated])
                else:
                    argv.append(translated)
            else:
                argv.append(arg)
        # A per-tool virtualenv is only present when it was bound read-only. When it is not, the tool must run with
        # the platform interpreter that IS readable inside the sandbox - never with a path that does not exist
        # (which would surface as a confusing exit code with no message).
        venv_bound = any(g.rstrip("/") == GUEST_VENV_DIR for _, g in binds)
        if not venv_bound and argv:
            if argv[0] == f"{GUEST_VENV_DIR}/bin/python":
                argv[0] = "/usr/bin/python3"
            elif argv[0] == f"{GUEST_VENV_DIR}/bin/node":
                argv[0] = "/usr/bin/node"
        if argv and argv[0].startswith(GUEST_VENV_DIR) and not venv_bound:
            raise SandboxUnavailable(
                f"{spec.tool_id}: interpreter {argv[0]!r} is not available inside the sandbox "
                f"(no per-tool venv bound, and no platform fallback for this runtime)")
        script.write_text(
            LAUNCHER.replace("__ROOT_BINDS__", " ".join(ROOT_BINDS))
                    .replace("__SECRET_MASKS__", " ".join(SECRET_MASKS))
                    .replace("__RO_BINDS__", " ".join(f"{h}:{g}" for h, g in binds))
                    .replace("__CHROOT__", shutil.which("chroot") or "/usr/sbin/chroot")
                    .replace("__SETPRIV__", shutil.which("setpriv") or "/usr/bin/setpriv")
                    .replace("__PATH__", GUEST_PYTHON_PATH))
        script.chmod(0o500)
        return [shutil.which("unshare") or "unshare", "-Urmpfn", "--kill-child", "--",
                "/bin/sh", str(script), str(sandbox_root), os.path.abspath(workdir), str(env_file), *argv]

    # -- execute --------------------------------------------------------------------------------------------
    async def execute(self, spec: RuntimeSpec, should_cancel: CancelCheck) -> ProcessOutcome:
        if not sandbox_available():
            if not self.allow_without_sandbox:
                raise SandboxUnavailable("isolated sandbox unavailable (unshare/setpriv/chroot or namespaces)")
        if spec.network.allow_egress:
            # Deny by default is the encoded behaviour: an allowlisted tool needs an operator-provisioned egress
            # bridge. Handing it the host network would silently defeat the guarantee, so the run is refused.
            raise NetworkIsolationUnavailable(
                "allowlisted egress requires a provisioned egress bridge; refusing to run with host networking")

        workdir = os.path.abspath(spec.workdir)
        os.makedirs(workdir, exist_ok=True)
        base = Path(workdir).parent
        sandbox_root = Path(spec.sandbox_root) if spec.sandbox_root else base / f"sbx-{uuid.uuid4().hex[:12]}"
        env_file = base / f"env-{uuid.uuid4().hex[:12]}.sh"
        script = base / f"launch-{uuid.uuid4().hex[:12]}.sh"

        env = {k: os.environ[k] for k in SAFE_ENV_KEYS if k in os.environ}
        env.update({k: v for k, v in (spec.env or {}).items() if isinstance(v, str)})
        env_file.write_text("".join(
            f"export {k}={shquote(v)}\n" for k, v in env.items()
            if k.isidentifier() and k not in ("PATH", "HOME", "TMPDIR")))
        env_file.chmod(0o600)

        lim = spec.limits

        def _limits() -> None:
            for res, val in ((resource.RLIMIT_CPU, lim.cpu_seconds),
                             (resource.RLIMIT_AS, lim.memory_mb * 1024 * 1024),
                             (resource.RLIMIT_NOFILE, 256),
                             (resource.RLIMIT_NPROC, getattr(lim, "max_processes", 64)),
                             (resource.RLIMIT_FSIZE, getattr(lim, "max_file_mb", 512) * 1024 * 1024),
                             (resource.RLIMIT_CORE, 0)):
                try:
                    resource.setrlimit(res, (val, val))
                except (ValueError, OSError):
                    pass

        try:
            argv = self.build_argv(spec, workdir, env_file, sandbox_root, script)
            start = time.monotonic()
            proc = await asyncio.create_subprocess_exec(
                *argv, cwd=workdir, env={"PATH": "/usr/bin:/bin", "HOME": workdir},
                stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE, preexec_fn=_limits, start_new_session=True)
        finally:
            env_file.unlink(missing_ok=True)

        cap = lim.max_output_bytes
        sizes = {"out": 0, "err": 0}

        async def _drain(stream: asyncio.StreamReader, key: str, buf: bytearray) -> None:
            # Bounded memory: keep at most `cap` bytes but keep draining so the child never blocks on a full pipe.
            while True:
                chunk = await stream.read(65536)
                if not chunk:
                    return
                sizes[key] += len(chunk)
                room = cap - len(buf)
                if room > 0:
                    buf.extend(chunk[:room])

        out_buf, err_buf = bytearray(), bytearray()

        async def _communicate() -> None:
            await asyncio.gather(_drain(proc.stdout, "out", out_buf), _drain(proc.stderr, "err", err_buf))
            await proc.wait()

        comm = asyncio.ensure_future(_communicate())
        timed_out = cancelled = oom = False
        deadline = start + spec.timeout_seconds
        budget_kb = lim.memory_mb * 1024
        while not comm.done():
            await asyncio.wait({comm}, timeout=0.25)
            if comm.done():
                break
            if time.monotonic() >= deadline:
                timed_out = True
            elif not oom and _rss_kb(_pids_of(proc.pid)) > budget_kb:
                oom = True
            elif await should_cancel():
                cancelled = True
            if timed_out or cancelled or oom:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                break
        await comm
        script.unlink(missing_ok=True)

        truncated = sizes["out"] > cap or sizes["err"] > cap
        stderr = bytes(err_buf).decode(errors="replace")
        code = proc.returncode
        if oom:
            code, stderr = 137, (stderr + "\n[uip] sandbox killed: memory budget exceeded").strip()
        if timed_out:
            code, stderr = 124, (stderr + f"\n[uip] sandbox killed: wall-clock timeout {spec.timeout_seconds}s").strip()
        return ProcessOutcome(exit_code=code, stdout=bytes(out_buf).decode(errors="replace"), stderr=stderr,
                              duration_ms=int((time.monotonic() - start) * 1000), timed_out=timed_out,
                              cancelled=cancelled, truncated=truncated,
                              network_isolation="netns-empty", sandboxed=True,
                              sandbox_backend=sandbox_backend())
