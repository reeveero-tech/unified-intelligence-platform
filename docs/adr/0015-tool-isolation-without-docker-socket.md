# ADR-0015: Tool isolation without giving workers the Docker socket

Status: Accepted (phase 1). Refines ADR-0008.

Context: the phase-0 compose file mounted /var/run/docker.sock into tool-worker (audit F-19): root-equivalent host access
next to third-party code. Docker alone is also not a sufficient boundary for untrusted code.
Decision (enforced in code, backend/app/security/tool_isolation.py, backend/app/runtime/base.py):
- No container gets the Docker socket.
- `isolation=container` tools are refused (isolation_unavailable) until a separate, hardened runner exists (phase 3:
  rootless runner / gVisor or Firecracker - decision pending).
- `process`/`venv` isolation is allowed only for trust=builtin|verified. Untrusted tools are always refused.
- Process isolation = no shell, scrubbed env, rlimits (CPU, memory, files), own process group, timeout/cancel kill, and
  for tools that need no internet an empty network namespace (`unshare -rn`). Workers run as non-root uid 10001.
- compose sets `seccomp=unconfined` on backend services so user namespaces work for `unshare`; this is a known
  trade-off documented in the phase report and to be replaced by a custom seccomp profile.
