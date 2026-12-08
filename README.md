# Unified Intelligence Platform (UIP)

Self-hosted platform for running intelligence / investigation / DFIR tools under one API, with provenance,
audit, isolation and network control. **Status is stated per component; nothing is "implemented" without a test.**

## What works today (verified by tests that were actually run)
| Area | State | Evidence |
|---|---|---|
| Auth, users, projects, permissions, cases, investigations (FastAPI) | working | `tests/integration/test_api.py` |
| PostgreSQL ORM + Alembic (24 tables) | working | `tests/integration/*` |
| Redis Streams queue, tool worker, scheduler, leases, retry, worker-loss recovery | working | `tests/integration/test_recovery.py` |
| Bounded-memory streaming of tool output | working | `tests/unit/test_runtime_hardening.py` |
| Refusal of non-builtin Python tools without their own venv | working | `tests/unit/test_runtime_hardening.py` |
| Manifest-driven retry (`retry_on` incl. `worker_lost`) in one place | working | `tests/unit/test_runtime_hardening.py` |
| Workflow engine: DAG, parallel, fan-out/fan-in, conditions, approvals, checkpoints, resume | working (engine) | `tests/unit/test_workflow_engine.py` |
| Egress proxy: deny-by-default allowlist per task, decisions logged with task/tool/project/user | working (component) | `tests/unit/test_egress_proxy.py` |
| Compose: no Docker socket, `cap_drop: ALL`, `no-new-privileges`, default seccomp everywhere, custom seccomp only for tool-worker | working | `docs/implementation/PHASE_2_REMEDIATION_AND_IMPORT_REPORT.md` |
| Source import pipeline (index → validate → mirror → license → deps → secret scan) | working, resumable | `sources/reports/import_summary.json` |
| Registry closure: one documented decision per source | working | `sources/reports/REGISTRY_CLOSURE.json`, `tests/structural/test_registry_closure.py` |
| Imported tool build + isolated verification (`scripts/tool_lifecycle.py`) | working | `docs/evidence/builds/*.json` |
| Real tools run end to end: YARA, oletools/rtfobj, an MCP server, a live HTTP API | working | `docs/execution/ACCEPTANCE.json` |
| Adapter contract (validate/prepare/execute/collect/cleanup) for cli, python, http_api, mcp, service | working | `docs/execution/ADAPTERS.md` |
| Durable workflows: PG checkpoints, DAG steps as tasks, resume, cancel | working | `tests/integration/test_workflow_api.py` |
| Resource manager: quota, global limit, queue backpressure, capacity, alerts | working | `tests/integration/test_resource_manager.py` |
| Artifact store + API, backup and verified restore | working | `docs/execution/RESTORE_EVIDENCE.json` |
| Operator UI: tools + requirements, tasks, results, workflows, runs, operations | working | `frontend/src/pages`, `frontend/src/__tests__` |

## Not done yet (see the report for details)
Hardened runner for untrusted/imported tools (so **no imported external project is runnable yet**), egress proxy wired
into the tool worker's network namespace, scoped secrets API + key rotation, workflow persistence in PostgreSQL + API/UI,
per-project dependency installation, vulnerability scanning of dependencies, 12 of 16 UI pages.

## Run
```
cp .env.example .env   # set POSTGRES_PASSWORD and UIP_MASTER_KEY (python -m app.cli gen-master-key)
docker compose up -d --build
PYTHONPATH=backend:. python -m pytest tests/structural tests/unit tests/integration -q   # needs UIP_TEST_PG_ADMIN_URL, UIP_TEST_REDIS_URL
```
## Importing projects
```
python scripts/index_sources.py           # merge sources/lists/*.md -> sources/index/source_index.json (dedup)
python scripts/validate_sources.py        # reachability, rename, archived, branch/commit, license (resumable)
python scripts/import_tool.py --max-batches 40 --batch-size 25 --workers 8   # mirrors + analysis (resumable)
python scripts/classify_projects.py && python scripts/import_report.py
```
Add new projects by appending `N. [Name](url)` lines to any file in `sources/lists/` and re-running the four commands.
