# Runbook — run, operate, back up and restore the platform

All commands are for the repository root. Nothing here needs Docker for the local profile; Docker is required only
for the container profile in `docs/runbooks/DEPLOYMENT.md`.

## 1. Start the platform (single host)

```bash
# prerequisites: PostgreSQL 16, Redis 7, Python 3.12
createdb uip
export UIP_DATABASE_URL='postgresql+asyncpg://user:pass@127.0.0.1:5432/uip'
export UIP_REDIS_URL='redis://127.0.0.1:6379/0'
export UIP_MASTER_KEY="$(python3 -c 'import os,base64;print(base64.urlsafe_b64encode(os.urandom(32)).decode())')"
export UIP_RUNTIME_DIR="$PWD/runtime"      # mirrors, per-tool venvs, build evidence
export PYTHONPATH=backend:.

(cd backend && alembic upgrade head)              # schema (0001 + 0002)
python -m app.cli create-admin --email admin@example.com   # prints the generated password
uvicorn app.main:app --host 127.0.0.1 --port 8080 &        # API + UI
python -m workers.tool_worker.main &                       # start 1..N tool workers
python -m workers.scheduler_worker.main &                  # retries, lease recovery, re-enqueue
```

Readiness: `curl -fsS http://127.0.0.1:8080/ready` (control plane + workers + consumer group).
Live state: `GET /api/v1/system/capacity` (host, queue, workers, alerts) and `GET /api/v1/system/metrics`.

## 2. Import and build a tool

1. Write `manifests/tools/<vendor>.<tool>.json` (source URL + pinned commit, `install.method`, `run.entrypoint`,
   `adapter`, `inputs`, `resources`, `health_check`).
2. Mirror, build and verify — evidence lands in `runtime/builds/<tool>.json`:

```bash
python scripts/tool_lifecycle.py mirror <vendor.tool>
python scripts/tool_lifecycle.py build  <vendor.tool>
python scripts/tool_lifecycle.py verify <vendor.tool>   # health_check inside `unshare -rn`
```

3. Restart the API (or call the registry sync) so the manifest is registered; the tool appears in `/api/v1/tools`.
   `python scripts/registry_closure.py` recomputes the per-source decision file.

## 2b. Add an API / MCP / service tool

- `http_api`: declare `adapter.request` (method, https url, query/headers/body templated from inputs or `{secret: NAME}`)
  and `adapter.response` (parser + artifact paths). The host must be in `network.declared_destinations`; anything else
  is refused as `network_blocked` before a socket opens. A `{secret: X}` header needs `X` in the manifest `secrets`
  and stored via the secrets manager.
- `mcp`: declare `adapter.command` (may use `RUNTIME:/envs/<tool>/bin/<server>`), `tool`, `arguments` and optional
  `env`. The adapter performs initialize → initialized → tools/list → tools/call and validates the arguments against
  the server's own schema.
- `service`: declare `adapter.start`, `port`, `health` and `request`. The service runs inside the task's namespace
  (loopback brought up by the driver), is probed until healthy, called once, then stopped; a service that never
  becomes healthy fails with `service_unhealthy`.
- All three record their phases in the task trace; check `GET /api/v1/tasks/<id>` → `result.lifecycle`.

## 3. Run a tool (API)

```bash
T=$(curl -s -X POST localhost:8080/api/v1/auth/login -H 'content-type: application/json' \
      -d '{"email":"admin@example.com","password":"..."}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')
curl -s -X POST localhost:8080/api/v1/tasks -H "authorization: Bearer $T" -H 'content-type: application/json' -d '{
  "project_id":"<uuid>","tool_id":"virustotal.yara",
  "inputs":{"rules":{"filename":"r.yar","content_base64":"<...>"},"target":{"filename":"s.bin","content_base64":"<...>"}}}'
curl -s localhost:8080/api/v1/tasks/<task-id> -H "authorization: Bearer $T"        # state, events, raw results
curl -s localhost:8080/api/v1/tasks/<task-id>/artifacts -H "authorization: Bearer $T"
```

Cancel: `POST /api/v1/tasks/<id>/cancel`. File inputs are capped at 2 MB in the JSON body and written to
`<data_dir>/work/<task>/<attempt>/inputs/` before the tool starts.

## 4. Run a workflow

```bash
curl -s -X POST localhost:8080/api/v1/workflows -H "authorization: Bearer $T" -H 'content-type: application/json' \
  -d '{"name":"scan-then-report","definition":{"max_parallel":2,"steps":[
       {"id":"scan","tool":"virustotal.yara","with":{"rules":"${inputs.rules}","target":"${inputs.target}"}},
       {"id":"report","tool":"uip.demo.echo","needs":["scan"],"with":{"message":"${steps.scan.output.text}"}}]}}'
curl -s -X POST localhost:8080/api/v1/workflows/<workflow-id>/runs -H "authorization: Bearer $T" \
  -H 'content-type: application/json' -d '{"project_id":"<uuid>","inputs":{...}}'
curl -s localhost:8080/api/v1/runs/<run-id> -H "authorization: Bearer $T"   # steps, events, task ids
```

A run that was `running` when the API died is resumed at startup: succeeded steps are not re-run, a step whose task
already succeeded is bound to its stored result, and `running` steps are re-dispatched.

## 5. Backup and restore (tested)

```bash
export UIP_ARTIFACT_DIR="$PWD/data/artifacts"
python scripts/backup.py --out /backups/uip-$(date +%Y%m%d-%H%M%S)         # pg_dump + artifacts.tar.gz + manifest
python scripts/backup.py --verify /backups/uip-...                          # re-hash without a database
python scripts/restore.py --backup /backups/uip-... --target-db uip_restore_test --json /tmp/restore.json
```

`restore.py` drops and recreates the target database, restores, compares row counts with the manifest, re-hashes
every artifact and reads back a succeeded task with its raw result and provenance. Exit 0 only if all hold.

## 6. Incident playbook

| Symptom | Check | Action |
|---|---|---|
| Tasks stay `queued` | `/system/capacity` → `workers` empty, `queue.length` growing | start a tool worker; check Redis |
| `alerts[].code=no_workers` | worker heartbeat keys `uip:workers:*` missing | start the worker process; the scheduler keeps tasks queued |
| Task stuck `running` | lease expired (`lease_expires_at` in the past) | scheduler turns it into `retrying` (worker_lost) or `failed`; no manual edit needed |
| Disk low | `/system/capacity` → `host.disk_free_gb`, `alerts` | prune `data/work/*` (task scratch) and expired artifacts; never delete `audit_log` |
| Submission refused `quota_exceeded` / `at_capacity` | `/system/capacity` → `tasks`, `limits` | wait for the queue to drain or raise `max_queued_per_project` / `max_running_global` deliberately |
| Restore suspected bad | run `scripts/restore.py` against the last backup | it fails loudly on count or hash mismatch |
