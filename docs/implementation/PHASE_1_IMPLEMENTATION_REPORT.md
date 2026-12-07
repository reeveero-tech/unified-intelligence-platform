# Phase 1 Implementation Report: bootable platform with a tested end-to-end execution cycle

Date: 2026-12-07 · Environment: Linux sandbox, Python 3.14 (image: 3.12), PostgreSQL 18 (local tests) / 16 (compose), Redis 7, Docker 29.1 + Compose 2.40, Node 22.
Every result below was produced by actually running the command named. Nothing is reported as passed without a run.

## 1. Files created or modified

**Created (implementation):**
- `backend/app/contracts/` (rewritten): `tasks.py`, `results.py`, `adapter.py`, `manifest.py`, `events.py`. `entities.py` unchanged.
- `backend/app/core/`: `config_manager.py`, `application.py`, `api_gateway.py`, `authentication.py`, `authorization.py`, `audit_logging.py`, `event_management.py`
- `backend/app/orchestration/`: `orchestrator.py`, `execution_state_manager.py`, `task_queue_manager.py`, `retry_manager.py`
- `backend/app/tools/`: `tool_registry.py`, `tool_execution_manager.py`
- `backend/app/runtime/`: `base.py`, `python_runtime.py`, `cli_runtime.py`, `__init__.py`
- `backend/app/integrations/`: `cli_adapter.py`, `input_mapping.py`, `output_mapping.py`, `integration_registry.py`
- `backend/app/security/`: `encryption_manager.py`, `secrets_manager.py`, `tool_isolation.py`, `network_access_policies.py`
- `backend/app/data/ingestion.py`
- `backend/app/monitoring/`: `application_logging.py`, `service_health.py`
- `backend/app/storage/`: `models.py` (new), `database.py`
- `backend/app/main.py`, `backend/app/cli.py` (new), `backend/app/__init__.py`
- Migrations: `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/versions/0001_initial_schema.py`
- Builtin tool: `backend/builtin_tools/uip_demo_echo/echo.py`, plus its manifest `manifests/tools/uip.demo.echo.json` (+ sidecar `.md`)
- Workers: `workers/common.py`, `workers/tool_worker/main.py`, `workers/scheduler_worker/main.py`, `workers/service_worker/main.py`, plus the package `__init__.py` files
- Frontend:
  - project files: `index.html`, `vite.config.ts`, `tsconfig.json`, `package-lock.json`, `Dockerfile`, `nginx.conf`, `.dockerignore`
  - app code: `src/main.tsx`, `src/App.tsx`, `src/api/client.ts`, `src/hooks.ts`, `src/styles.css`, `src/components/StateBadge.tsx`
  - pages: `src/pages/{Login,Dashboard,ToolCenter,TaskMonitor,ResultsViewer}.tsx`
  - tests: `src/__tests__/app.test.tsx`
- Tests: `pytest.ini`, `tests/conftest.py`, and `tests/integration/` (`conftest`, `contracts`, `migrations`, `connectivity`, `api`, `e2e`, `recovery`, `runtime`, `security`)
- ADRs: `docs/adr/0014-…`, `0015-…`, `0016-…`; `.dockerignore`

**Modified:**
- `manifests/schema/tool-manifest.schema.json` (v2):
  - added `capabilities`, `trust`, `adapter`, `resources`, `retry` and `health_check`
  - inputs are now typed
  - the id may contain dots
  - added the `internal` source type and the `process` isolation level
- `backend/pyproject.toml`, `backend/Dockerfile`, `docker-compose.yml`, `.env.example`, `.gitignore`, `Makefile`
- `frontend/package.json` (+ sidecar), `frontend/src/components/graph/CytoscapeGraph.tsx` (header clarified)
- `tests/structural/*` (exclude generated directories), `docs/architecture/ARCHITECTURE_DECISIONS.md` (ADR 14–16)
- `db/schema.sql`: header now marks it as superseded
- `FILE_MAP.md` and `ARCHITECTURE_INDEX.json` regenerated

No component, directory or planned module was deleted. Modules not implemented in this phase keep their specification and still raise `NotImplementedError`.

## 2. What is now actually implemented

| Area | Implemented |
|---|---|
| Config | Typed settings from env (+ YAML defaults). Fails fast on a missing URL, a placeholder password, or a master key that is not 32 bytes. Secrets are `SecretStr`. |
| API | FastAPI app with lifespan; `/health` and `/ready` (DB, migration head, Redis, worker heartbeats); `/api/v1` covers auth, users, projects, members, cases, investigations, tools, tasks, cancel, and audit verify. |
| Auth / RBAC | argon2id passwords; opaque session tokens stored only as a hash, with expiry and revocation. Project roles are owner, analyst and viewer. Platform admins get no implicit project access or execution rights. There are no default accounts. |
| Database | 24 tables, constraints (state and role checks, uniqueness, FKs) and indexes. Alembic upgrade, downgrade and upgrade again is tested. The api container migrates on start. |
| Queue | Redis Streams with a consumer group. Messages are ACKed only after the outcome is committed; XAUTOCLAIM recovers orphans. Retries with exponential backoff and reconnects automatically. |
| Orchestration | Submit validates inputs against the manifest and checks that the case or investigation belongs to the project. Every state change goes through the state machine (ADR-0014) with an event, and terminal states are audited. Cancel works whether the task is queued or running. |
| Workers | `tool_worker` runs tasks with a lease and heartbeat. `scheduler_worker` handles due retries, lease-expiry recovery, and re-enqueueing tasks that missed the stream. `service_worker` refuses long-running tools until the container runner exists. All three heartbeat, stop gracefully, and run as non-root. |
| Execution | Registry → `CliAdapter` (declarative argument and output templates, so a tool needs no code) → `PythonRuntime` / `CliRuntime`. The process is spawned without a shell, with a scrubbed environment, rlimits, its own process group, a timeout and a cancel kill. A tool that needs no internet runs in an empty network namespace. |
| Policies | Isolation: untrusted and container-isolated tools are refused. Network: tools that need internet are blocked in offline mode. Both are enforced in code (ADR-0015). |
| Results | `raw_results` stores stdout, stderr, exit code, sha256, duration and isolation. `provenance` stores tool, version, manifest hash, inputs hash and attempt. `entity.*` artifacts become entities, linked through `entity_provenance`, with `entity_revisions`. |
| Integrity | `audit_log` is hash-chained with a serialized append, and tampering is detected. The `evidence_custody` table is hash-chained, but there is no write API yet (see §7). |
| Secrets | AES-256-GCM with the secret name as AAD. Values are resolved in the worker only, injected as env vars, redacted from logs, and every access is audited. |
| Frontend | Login; Dashboard (live readiness); Tool Center (the registry); Task Monitor (create or select a project, a form generated from the manifest inputs, live list); Results Viewer (state, timings, artifacts, raw output per attempt, provenance, entities, events, cancel). The 12 other planned pages appear as disabled navigation entries. |

## 3. How to run

```bash
cd uip
cp .env.example .env            # fill POSTGRES_PASSWORD and UIP_MASTER_KEY (no defaults; compose refuses to start without them)
docker compose up --build -d    # postgres, redis, api (runs migrations), tool/scheduler/service workers, frontend
docker compose exec -e UIP_BOOTSTRAP_PASSWORD='<12+ chars>' api python -m app.cli create-admin --email you@example.com
open http://127.0.0.1:8080       # console (nginx proxies /api); API also on 127.0.0.1:8000
```
Tests:
```bash
UIP_TEST_PG_ADMIN_URL=postgresql+asyncpg://postgres:<pw>@127.0.0.1:5432/postgres \
UIP_TEST_REDIS_URL=redis://127.0.0.1:6379/15 python3 -m pytest tests -q
cd frontend && npm ci && npm test && npm run build
```

## 4. Services started and verified (Docker Compose, real run)

`docker compose up --build -d` built all images and started 7 services. Ports are published on 127.0.0.1 only.

| Service | Status observed |
|---|---|
| postgres | healthy |
| redis | healthy |
| api | healthy, migrations applied |
| tool-worker | up |
| scheduler-worker | up |
| service-worker | up |
| frontend | up, serving the UI |

`GET 127.0.0.1:8080/ready` (through the frontend's nginx) returned `{"ready":true,"checks":{"database":"ok","migrations":"ok","redis":"ok","workers":[scheduler…, service-worker…, tool-worker…]}}`.

Inside `tool-worker`: `/var/run/docker.sock` is absent and the process runs as uid 10001.

The first compose build **failed**: the frontend `tsc` could not find Node types. Local builds had passed only because the types leaked in from the parent workspace. Fixed by adding `@types/node`; the second build succeeded.

## 5. Test results

**Backend integration: 45 passed / 0 failed** (`pytest tests/integration`, real PostgreSQL 18 and Redis, isolated database `uip_it`, Redis db 15). Run 3 times consecutively, all green.

| Requirement | Tests |
|---|---|
| 1. Contracts / ToolManifest | `test_contracts.py` (12): manifest valid and rejected cases, envelope version guard, terminal states, input validation, no-shell argv, output mapping, error classification, event catalog |
| 2. DB creation / migrations | `test_migrations.py` (2): upgrade → downgrade base → upgrade; constraints present |
| 3. PostgreSQL / Redis connectivity | `test_connectivity.py` (3): select 1 + migration head, stream round trip, reconnect after the server kills the client |
| 4. Create / retrieve task, API | `test_api.py` (7): health/ready, login/logout, admin separation, RBAC (404/403), create + list + detail, 422 validation, case ownership |
| 5–7. Worker consumption, full cycle, ResultEnvelope + provenance | `test_e2e.py::test_full_cycle`, `test_entity_reuse_links_second_provenance`, `test_audit_tamper_detected` |
| 8. Failure / timeout / cancel | `test_failure_retries_then_fails`, `test_timeout`, `test_cancel_while_running`, `test_cancel_while_queued` |
| 9. Worker restart and recovery | `test_recovery.py`: a real worker subprocess is SIGKILLed mid-task and the task finishes on attempt 2; a submit while Redis is down is not lost; service worker |
| Isolation / security | `test_runtime.py` (8): netns blocks egress, memory rlimit, env scrubbed, refusals, offline block, shell metacharacters literal. `test_security.py` (3) |

**Frontend: 3 passed** (Vitest, jsdom; fetch is stubbed at the network boundary). Login stores the token, login shows the backend error, and the task list renders states and links. `tsc -b` is clean and `vite build` succeeds.

**Structural:** see the line at the end of this report (run after regenerating the index).

**10. Basic UI:** the backend API is covered by real integration tests. UI behaviour is covered by the jsdom tests above. **No browser end-to-end test** (Playwright) was written or run. The live check of the UI was limited to `curl` of the served `index.html` and of the API through the same nginx origin.

**11. Docker Compose:** executed for real (§4 and §6). This is a manual acceptance run, not an automated test file.

## 6. End-to-end cycle results

**In tests** (`test_full_cycle`): API submit → `task_runs` row → Redis stream → worker → registry → CliAdapter → PythonRuntime in an empty netns → `echo.py` → ResultEnvelope → raw_results + provenance + entity (username) + entity_provenance → `succeeded`.

- Events in order: `pending→queued`, `queued→running`, `task.result_stored`, `running→succeeded`.
- The audit chain verifies.

**In Docker Compose** (via `127.0.0.1:8080/api/v1`):
- **Normal run:** the task `compose-e2e` reached `succeeded` on attempt 1 with `network_isolation=netns`.
  - Raw stdout: `{"echo": "compose-e2e", ...}`.
  - One provenance row, and the entity `username: compose-e2e` linked to it.
  - `/admin/audit/verify` returned `ok: true`.
- **Worker crash:** a 15-second sleep task was started, then the `tool-worker` container was SIGKILLed while the task was `running` and restarted.
  - Final state: `succeeded`, attempt 2.
  - Event trail: `running → task.lease_expired → retrying → queued → running → task.result_stored → succeeded`.

## 7. Remaining problems and their causes

| Problem | Why it remains |
|---|---|
| `seccomp=unconfined` on backend containers | Needed so `unshare -rn` (user and network namespaces) works inside Docker. To be replaced by a custom seccomp profile or by the phase-3 runner. Documented in ADR-0015. |
| Container-isolated and untrusted tools cannot run | Deliberate. They need a hardened runner that does not use the host Docker socket (phase 3). The technology choice is open. |
| Egress allowlists are not enforced for tools that need internet | This needs the egress proxy (phase 6). Today the decision and the declared destinations are recorded, and no-egress tools are fully cut off. |
| Only the `cli` adapter and the `python`/`cli` runtimes exist | The rest (node, go, rust, java, dotnet, php, docker, http, mcp, …) remain specifications. |
| Single master key, no rotation or re-wrap | Envelope data keys and rotation are phase 6. `key_id` is stored to allow it. |
| Evidence custody and workflow checkpoints have tables only | No API or engine uses them yet. |
| Error responses use FastAPI's `{"detail"}` | Not the unified envelope described in `api_gateway` spec. |
| Task events are polled | Redis pub/sub is published but there is no SSE endpoint yet. |
| Login has no rate limiting or lockout | Not implemented. |

## 8. Gaps blocking the next phases

1. **Workflow engine:** no definition schema or DSL, no DAG expansion, no fan-out, conditions or approval gates. The persistence (`runs.checkpoint`, `task_runs.run_id/step_id`) exists, but nothing drives it.
2. **Hardened isolation runner for untrusted tools** (ADR-0015 open decision). This is the prerequisite for importing third-party projects.
3. **Installation manager:** per-tool venvs and builds (`runtime/envs/<id>`), version pinning, and health checks executed from `manifest.health_check`.
4. **Source list:** `sources/input-sources.md` is still empty, so indexing and import cannot start.
5. **Capability-based tool selection and a compatibility matrix:** the data (`capabilities`, typed inputs) exists; the engine does not.

## 9. Recommendation for the next phase

**Phase 2: Workflow Engine + isolation runner decision.** In order:
1. ADR and spike for the untrusted-tool runner (rootless container runner vs gVisor/Firecracker), with an egress proxy.
2. Workflow schema (`manifests/schema/workflow.schema.json`): steps, bindings, parallel and fan-out, failure policy, human approval gate state.
3. Workflow engine on the existing state machine, persisting checkpoints and resume.
4. Installation manager for `pip`/venv tools, then import 5–10 real tools once the source list is provided.

The orchestrator, queue, contracts and runtime interfaces built in this phase do not need redesign for this. A new tool is a manifest plus, at most, a new runtime driver or adapter type.

---
Structural tests (`pytest tests/structural`, run after regenerating the index): **6 passed in 0.28s**
