# Runbook — deployment profiles

## Local profile (no containers)
See `docs/runbooks/OPERATIONS.md` §1. One host runs PostgreSQL, Redis, the API and one or more workers. This is the
profile the acceptance evidence (`docs/execution/ACCEPTANCE.json`) was produced on.

## Container profile (docker compose)
`docker-compose.yml` keeps the hardening from phase 2: no Docker socket, `cap_drop: ALL`, `no-new-privileges`,
default seccomp (custom seccomp only for the tool worker), read-only root filesystems where possible.

```bash
cp .env.example .env    # set POSTGRES_PASSWORD and UIP_MASTER_KEY
docker compose up -d --build
curl -fsS http://127.0.0.1:8080/api/ready
```

Limits to know before scaling:
- `isolation=container` is **refused** by `security/tool_isolation.py` today; imported tools run under the process
  runtime (`unshare -rn` + rlimits) and only with `trust=verified`. Do not lower this to run untrusted code.
- The tool worker has no Docker socket by design; a containerised tool needs a separate runner service (not built).
- Artifact storage is local to the host; point `UIP_ARTIFACT_DIR` at a persistent volume before relying on restore.

## Updating
1. `alembic upgrade head` (migrations are additive; `0002` adds `artifacts`).
2. Restart API, then workers (workers drain: SIGTERM finishes the current task lease).
3. Run `pytest tests/structural tests/unit tests/integration` with `UIP_TEST_PG_ADMIN_URL`/`UIP_TEST_REDIS_URL` set,
   then `python scripts/registry_closure.py --check`.
