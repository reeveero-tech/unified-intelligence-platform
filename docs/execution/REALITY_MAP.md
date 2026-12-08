# Reality map — what the platform actually is (Phase 0 gate)

Measured on 2026-12-08 against branch `feat/platform-runtime` (base `fix/p0-stage0-ci-and-reports`, head `bb76825`
→ this branch's commit), not taken from earlier reports. Every row states what was *executed* to prove it.

## 1. Repository and CI state at the start of this phase

| Item | Verified value | How it was verified |
|---|---|---|
| Base commit | `bb76825` (10 commits ahead of `main` `3d5f184`) | `git log`, `git merge-base` |
| PR #1 | OPEN, `mergeStateStatus=CLEAN`, 5 required checks green on the PR event (run 47994085323) | `gh pr list --json …` |
| Branch protection on `main` | 5 required contexts, strict | configured in the previous round; not changed here |
| Local test suite on the base | 164 passed | `pytest tests/structural tests/unit tests/integration` against real PostgreSQL 16 + Redis 7 |

## 2. Host resources (this executor, measured)

4 vCPU, 8,027 MB RAM (≈7.1 GB available), 31.5 GB disk with 17.5 GB free, no GPU. No Docker/podman at the start;
PostgreSQL 16 and Redis 7 were installed from Ubuntu packages for this work (they are dependencies of the platform,
not of the tests). `unshare -rn` works, so an empty network namespace is a real isolation boundary here. Network
egress works (mirrors and package installs succeeded).

## 3. Component reality — implemented vs simulated vs data-only

Legend: **works** = exercised by a test or a recorded run on this host; **partial** = the mechanism exists but a
declared part is missing; **stub** = a 28–30 line module with a docstring and no behaviour; **data** = registry /
report material only.

| Area | State | Evidence |
|---|---|---|
| FastAPI app, auth, sessions, RBAC, projects/cases/investigations | works | `tests/integration/test_api.py` |
| PostgreSQL schema (25 tables) + Alembic migrations (0001, 0002) | works | `tests/integration/test_migrations.py` |
| Redis Streams queue, leases, retry, worker-loss recovery | works | `tests/integration/test_recovery.py` |
| Task execution path API → queue → worker → adapter → runtime → result | works | `tests/integration/test_e2e.py`, acceptance run |
| Process runtime: no shell, scrubbed env, rlimits, `unshare -rn`, bounded output, timeout, cancel | works | `tests/integration/test_runtime.py`, acceptance `isolation: netns` |
| Adapters | **implemented for four shapes**: `cli`, `python` (per-tool venv), `http_api` (allowlisted HTTPS, live run), `mcp` (stdio JSON-RPC, live run), `service` (supervised local HTTP, real-process test); `docker` refused | `backend/app/integrations/`, `docs/execution/ADAPTERS.md` |
| Imported tools runnable | **3 real tools** (`virustotal.yara`, `decalage2.oletools`, `andybrandt.mcp-simple-pubmed`) plus the `openalex.works` external API, plus builtin `uip.demo.echo` | `docs/evidence/builds/*.json`, acceptance run ids |
| Workflow engine (DAG, parallel, fan-out/in, conditions, approvals, checkpoints) | works (pure engine) | `tests/unit/test_workflow_engine.py` |
| Workflow persistence + API + production executor | **new in this phase**: definitions and checkpoints in PostgreSQL, steps as real tasks, output passing, resume, cancel | `tests/integration/test_workflow_api.py` |
| Resource manager | **new in this phase**: per-project quota, global running limit, queue backpressure, capacity snapshot, alerts | `tests/integration/test_resource_manager.py` |
| Artifact store | **new in this phase**: content-addressed, sha256, media type, retention, integrity, API download | `tests/unit/test_artifacts.py`, `tests/integration/test_artifacts_api.py` |
| Backup / restore | **new in this phase**: `pg_dump` + artifacts archive + manifest, restore into a clean database with re-hashing and a readable task | `docs/execution/RESTORE_EVIDENCE.json` |
| Observability | **partial**: structured logs, task events, `/system/capacity`, `/system/metrics`, alerts; no external metrics backend, no distributed tracing | `api_gateway.py` |
| Secrets | works for the env-injection path (`secrets_manager.resolve`), encrypted at rest; no rotation UI | `tests/integration/test_security.py` |
| Egress proxy | component works (unit-tested), **not yet wired** into the worker's network namespace | `tests/unit/test_egress_proxy.py` |
| Frontend | **partial, broader**: 7 pages wired to the API — Dashboard, Tool Center (requirements/limits), Task Monitor, Results (artifact download), Workflows (editor + launch), Run detail (steps/tasks/trace/cancel), Operations (workers/queue/resources/alerts); 10 placeholders remain (projects, entities, graph, timelines, admin) | `frontend/src/App.tsx` |
| Source registry | **data** (1,067 canonical sources + evidence per source), now closed with one decision each | `sources/reports/REGISTRY_CLOSURE.json` |
| Mirror store | **data only, not durable**: 375 mirrors were recorded on a previous host and the store is gitignored; none are present here | `sources/reports/import_summary.json` |
| Stub modules (no behaviour) | 23 modules of 28–30 lines under `tools/`, `storage/`, `runtime/`, `orchestration/` (e.g. `tool_catalog`, `backup_system`, `go_runtime`, `workflow_designer`) | line-count audit, this document's commit |

## 4. What is *not* a capability, despite the file names

`backend/app/tools/tool_catalog.py`, `tool_installation_manager.py`, `storage/backup_system.py`,
`storage/recovery_system.py`, `runtime/{go,node,java,rust,php,dotnet,typescript,webapp}_runtime.py`,
`orchestration/{workflow_designer,job_dispatcher,dependency_execution,…}.py` are **placeholders**. The catalog the API
serves comes from `manifests/tools/*.json` through `tools/tool_registry.py`; backup/restore is
`scripts/backup.py` + `scripts/restore.py`; the workflow engine is `orchestration/workflow_engine.py`.

## 5. Risks and limits that shape the remaining phases

1. **Storage**: 17.5 GB free against 39.6 GB of recorded mirrors. A full mirror restore is impossible here; imports
   must be selected by size, and the durable mirror store needs an external location.
2. **No containers**: `docker`/`podman` are absent, so `isolation=container` and untrusted code stay refused. The
   available boundary is `unshare -rn` (empty netns) + rlimits + scrubbed env + non-root user for `verified` tools.
3. **Tool breadth**: the inventory is dominated by Python/CLI projects (adapters `python`/`cli` cover the majority);
   API/service/MCP sources need adapters before they can be called runnable.
4. **Licensing**: 76 sources have no established rights (no licence file, restricted, unknown) and are rejected by
   policy; copyleft is allowed for local execution but flagged.
5. **Single host**: the queue and worker roles are separate processes but share one machine; "multi-node" behaviour is
   proven only as worker-loss recovery, not as real horizontal scale.
6. **UI gap (narrowed)**: the operator journey (find a tool → read its requirements → run it → follow a workflow →
   read the trace → download artifacts) is now in the browser; what remains is project/case administration and the
   entity/graph/timeline views.
