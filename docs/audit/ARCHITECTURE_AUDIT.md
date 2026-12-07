> **HISTORICAL BASELINE (pre-Phase-1 skeleton).** This audit describes the 240-file skeleton before any implementation. It is kept as a record and does NOT describe the current state. Current state: `docs/audit/INDEPENDENT_REVIEW_2026-12-07.md` (external review) and `docs/implementation/PHASE_2_REMEDIATION_AND_IMPORT_REPORT.md` (remediation + import evidence).

# Architecture Audit — Unified Intelligence Platform (phase 1 skeleton)

Date: 2026-12-07 · Scope: every file under `uip/` (240 files at audit time) · Method: reading the files plus read-only checks (grep, listing, JSON schema property extraction).
Policy: a spec file is **not** evidence of functionality. Nothing in `backend/app/**` (except `contracts/`) is implemented; every class raises `NotImplementedError`.

Tests actually run: the 6 structural tests in `tests/structural/` were executed manually with a plain Python runner on the original 240 files and passed. **pytest is not installed** in the audit environment, so they have never run under pytest. Adding this report breaks `test_index_matches_tree` until `ARCHITECTURE_INDEX.json` is regenerated (see F-30). No integration, unit, frontend, Docker or SQL tests exist or were run.

Severity: CRITICAL = blocks phase 2 or makes a core requirement impossible · HIGH = will cause rework if not fixed before implementation · MEDIUM = must be fixed during the relevant phase · LOW = hygiene.

---

## 1. Design-complete components (specified, coherent, with a contract)

| Component | Evidence |
|---|---|
| Task state machine | `backend/app/contracts/tasks.py` (`TaskState`, `ALLOWED_TRANSITIONS`) |
| Unified result format | `backend/app/contracts/results.py`, ADR `docs/adr/0010-unified-resultenvelope.md` |
| Manifest schema (fields requested by user) | `manifests/schema/tool-manifest.schema.json`, parity with `backend/app/contracts/manifest.py` |
| Storage strategy (PG + Redis + local files) | `docs/architecture/DATABASE_DESIGN.md`, ADR 0005/0006/0007 |
| Network transparency model | `manifests/schema/...json` → `network.evidence`, `security/network_access_policies.py`, `network/network_request_logging.py`, `db/schema.sql` (`network_requests`) |
| Secrets model (refs, envelope encryption) | `security/secrets_manager.py`, `security/encryption_manager.py`, `contracts/tasks.py` (`secret_refs`) |
| Source classification | `sources/source-index.schema.json`, `scripts/index_sources.py` (spec only) |

"Design-complete" means the design is coherent. None of these is implemented beyond dataclasses.

## 2. Requested components: verification

| Component | Status | Severity | Evidence / finding |
|---|---|---|---|
| Capability Registry | **Missing** | CRITICAL | The manifest schema has no `capabilities` field (properties: api_requirements…version). `tools/tool_catalog.py` mentions "capability" facets and `tools/tool_registry.py` "lookup by capability" with no data source. |
| Tool Selection Engine | **Missing** | HIGH | No module chooses a tool for a given input type or goal. `workflow_designer.py` only offers a palette. Depends on the Capability Registry. |
| Workflow State Persistence | **Partial** | CRITICAL | `db/schema.sql` has `runs` and `task_runs`. There is no step id or graph snapshot per run, and no checkpoint or resume concept: `grep resume/checkpoint` returns 0 matches. `TaskEnvelope` has no `step_id` or `workflow_version`. |
| Data Lineage | **Partial** | HIGH | `data/provenance.py` and the `provenance` table exist. Entities and relationships hold `provenance_ids` only in the Python contract (`contracts/entities.py`); `db/schema.sql` has no join table, so lineage is not storable. There is no link from provenance to input artifacts. |
| Evidence Chain | **Partial** | HIGH | `evidence.custody jsonb` plus `intelligence/evidence_management.py`. The custody log is mutable JSONB, not hash-chained. Only `audit_log` has `prev_hash`/`hash`. There is no contract type for Evidence. |
| Human Approval Gates | **Missing** | CRITICAL | `grep approval` returns 0 matches. There is no `awaiting_approval` state in `ALLOWED_TRANSITIONS` and no approvals table. This is needed for sensitive tools and for sending data to external APIs. |
| Execution Sandbox | **Partial** | HIGH | `security/tool_isolation.py`, `runtime/docker_runtime.py`, ADR 0008. No resource-limit fields in the manifest (`system_requirements` only has `min_memory_mb` and `gpu`); no seccomp or capability profile; `docker-compose.yml` mounts `/var/run/docker.sock` into `tool-worker`, which gives that worker root-equivalent access to the host. |
| Compatibility Matrix | **Missing** | MEDIUM | Inputs and outputs are typed by a free string (`inputs[].type`) with no registry tying them to `contracts/entities.py::ENTITY_TYPES`. `orchestration/inter_tool_communication.py` claims "type compatibility checks via manifest IO types" that the schema cannot support. There is no OS/arch/runtime compatibility record. |
| Tool Health Monitoring | **Partial** | MEDIUM | `tools/tool_health_checker.py` reads a "manifest health spec" that does not exist in the schema. `HealthStatus` is referenced but never defined. |
| Failure Recovery | **Partial** | HIGH | `retry_manager.py`, `timeout_manager.py`, XCLAIM mentioned in `workers/tool_worker/main.py`. There is no idempotency key (0 matches), no orchestrator crash recovery (rebuilding in-flight runs from the DB), and no compensation/cleanup contract. |
| Resource Scheduling | **Partial** | MEDIUM | `parallel_execution_manager.py` mentions "per-tool limits from manifest" that are not in the schema. There is no CPU/memory-aware admission and no queue priority field in `TaskEnvelope`. |
| Tool Version Management | **Partial** | MEDIUM | `tools/tool_version_manager.py`, `tools/tool_update_manager.py`, and `source.commit` in the schema. `tools.installed_version` holds one version only, so two versions cannot be installed side by side. `TaskEnvelope.tool_version` exists, but there is no table of installed versions. |

## 3. Findings

### Contracts and integration
- **F-01 CRITICAL** — Undefined types referenced across 14+ specs: `ProcessOutcome` (14 files), `ToolResult` (12), `HealthStatus`, `ServiceHandle`, `RuntimeSpec`, `RunRequest`, `TaskGraph`, `WorkflowDefinition`, `Principal`, `FileRef`. None are in `backend/app/contracts/`. `RuntimeDriver.execute` returns an untyped `dict`, and `ToolAdapter.parse_output(outcome: dict)` takes one, so the runtime-to-adapter boundary has no contract. Files: `backend/app/contracts/adapter.py`, `backend/app/runtime/*.py`, `backend/app/integrations/*.py`.
- **F-02 HIGH** — Naming conflict: the specs say adapters output `ToolResult`, while the contract and ADR 0010 say `ResultEnvelope`. Files: `integrations/cli_adapter.py`, `tools/tool_execution_manager.py`, `contracts/results.py`.
- **F-03 HIGH** — Adapter binding is not in the manifest. Nothing says which adapter type, argument template or output parser a tool uses (`run.command` only). Without it, every tool needs code and the 1000-tool goal fails (see F-20). File: `manifests/schema/tool-manifest.schema.json`.
- **F-04 HIGH** — `TaskEnvelope` lacks `step_id`, `workflow_version`, `idempotency_key`, `priority`, `requested_by` and resource limits. File: `contracts/tasks.py`.
- **F-05 MEDIUM** — `Artifact.type` is a free string. It is not validated against `ENTITY_TYPES` and there is no artifact type registry. Files: `contracts/results.py`, `contracts/entities.py`.
- **F-06 MEDIUM** — `contracts/manifest.py::ToolManifest` is a loose dataclass of `dict`s. Only the required-field list matches the schema; nested shapes are not mirrored. Changes to the schema will drift silently.
- **F-07 LOW** — `collection/README.md` contains a contradictory sentence: a manifest beside the tool "is NOT used", and manifests live in `manifests/tools/`. Needs rewording.

### Orchestration and workflow engine
- **F-08 CRITICAL** — There is no workflow definition format: no schema file, no DSL. ADR "Open" lists it as undecided. Parallelism, branching (`conditional steps` is only a bullet in `workflow_engine.py`), fan-out/fan-in over lists of entities, loops, and sub-workflows are unspecified. Files: `orchestration/workflow_engine.py`, `docs/architecture/ARCHITECTURE_DECISIONS.md`.
- **F-09 HIGH** — Resume and recovery are not designed: nothing covers re-running from a failed step, reusing cached results, or rebuilding orchestrator state after a restart. `ORCHESTRATION_DESIGN.md` describes only the happy path plus retry.
- **F-10 HIGH** — The failure policy for dependent steps is a single bullet ("failure propagation policy" in `dependency_execution.py`). Skip, fail-fast and continue-on-error are not modelled in contracts or states (no `skipped` state).
- **F-11 MEDIUM** — Single-writer assumption: optimistic locking (`task_runs.row_version`) exists, but there is no rule for which process owns state transitions: the orchestrator in the API process or the worker. Files: `execution_state_manager.py`, `workers/tool_worker/main.py`.
- **F-12 MEDIUM** — Responsibility overlap between the scheduler and the timeout sweeper: `workers/scheduler_worker/main.py` runs the sweeper while `orchestration/timeout_manager.py` owns deadlines.

### Multi-language runtime
- **F-13 HIGH** — The runtime images or toolchains for Go, Rust, Java, .NET and PHP are not specified anywhere: the backend image is `python:3.12-slim`, and the non-Docker runtimes in `backend/app/runtime/*` would need those toolchains inside `tool-worker`. A decision is needed: run every non-Python tool in a per-tool container (consistent with ADR 0008), which makes the language drivers build-time recipes. Not documented.
- **F-14 MEDIUM** — `runtime/webapp_runtime.py` (long-running services) vs `workers/service_worker/main.py`: there is a supervisor overlap, and `service_worker` is **not in `docker-compose.yml`**.
- **F-15 MEDIUM** — `typescript_runtime` and `node_runtime` overlap, and so do `cli_runtime` and `shell_runtime`. Merge them or document the distinction.

### Data, results, provenance
- **F-16 HIGH** — There is no lineage table (entity↔provenance, relationship↔provenance, artifact↔provenance), so `data/provenance.py` cannot be implemented on `db/schema.sql`.
- **F-17 MEDIUM** — There is no table for raw results (the `task_runs.result jsonb` column only) or for normalized records and the quarantine table that `data/validation.py` mentions. Revision tables for `data/versioning.py` are also missing.
- **F-18 MEDIUM** — Entity dedup has no uniqueness constraint (`entities(type, value)` is not unique or indexed), and there are no indexes at all in `db/schema.sql`.

### Secrets, network, isolation
- **F-19 CRITICAL** — Docker socket mounted into `tool-worker` (`docker-compose.yml`). Combined with running untrusted third-party code, this is the largest security risk. Mitigations need a decision before phase 3: a socket proxy, rootless Docker, or a separate runner.
- **F-21 HIGH** — There is no egress proxy service in `docker-compose.yml`, although `NETWORK_DESIGN.md` relies on it to enforce and log container traffic. Today the network policy is design-only.
- **F-22 MEDIUM** — Key management: the master key comes from an env var (`config/default.yaml` → `UIP_MASTER_KEY`, `.env.example`). Rotation re-wrap and key-id versioning appear only as text; `secrets.key_id` exists in the schema, which is good.
- **F-23 MEDIUM** — Secret access is not scoped per tool. Nothing links which tool may resolve which secret beyond `execution_permissions.py` prose.

### Scalability (1000+ tools without core changes)
- **F-20 CRITICAL** — Achievable only if adapters are declarative. Today `integrations/cli_adapter.py` mentions "argument templating", but the manifest has no field for templates or parsers (F-03), and the plugin entry-point route (`tools/plugin_manager.py`) implies Python code per tool. The manifest needs a declarative `adapter` section, with code plugins as the exception.
- **F-24 HIGH** — Storage: 1000 git mirrors with LFS plus per-tool Docker images and venvs. There is no disk budgeting, lazy-install policy or image pruning. `monitoring/disk_monitoring.py` only alerts. Not in `DEPLOYMENT_DESIGN.md`.
- **F-25 MEDIUM** — `collection/` stored inside the main git repo (ADR 0001) would explode its size. A decision is needed between git submodules, an external mirror store, or a gitignored import area. Not documented.
- **F-26 MEDIUM** — The registry loads every manifest from files (`tools/tool_registry.py`), and the sync and indexing strategy for over 1000 entries is unspecified.

### Build and repository hygiene
- **F-27 HIGH** — The containers cannot start as written. `docker-compose.yml` runs `python -m workers.tool_worker.main` with build context `./backend`, but `workers/` is outside that context; `workers/`, `workers/*/` and `backend/app/` have no `__init__.py`; the `backend/Dockerfile` runs `pip install .` before copying `app/`. Never executed.
- **F-28 HIGH** — The frontend cannot build: there is no `index.html`, `main.tsx`, `vite.config.ts` or `tsconfig.json` in `frontend/`. `App.tsx` exports only a route list.
- **F-29 MEDIUM** — There is no CI configuration, and pytest is not a usable dependency in the current environment.
- **F-30 LOW** — `tests/structural/test_file_map.py` will fail until `ARCHITECTURE_INDEX.json` and `docs/architecture/FILE_MAP.md` are regenerated to include this audit file. The audit deliberately did not modify existing files.
- **F-31 LOW** — Missing docs layout: there is no `CONTRIBUTING`, license decision for the platform itself, or a policy for redistributing third-party sources, which matters if the repo is made public.

## 4. Architectural overlaps (summary)

| Overlap | Files |
|---|---|
| Audit vs security audit | `core/audit_logging.py`, `security/security_audit.py` (acceptable if security_audit only writes through audit_logging; state it) |
| Authorization vs access control vs execution permissions | `core/authorization.py`, `security/access_control.py`, `security/execution_permissions.py` |
| Search index vs search engine | `storage/search_index.py`, `intelligence/search_engine.py` |
| Service supervision | `runtime/webapp_runtime.py`, `workers/service_worker/main.py` |
| External API handling in three places | `network/external_api_manager.py`, `integrations/external_service_connectors.py`, `runtime/external_api_runtime.py` |
| Credentials | `security/credential_storage.py`, `network/external_service_authentication.py`, `tools/tool_configuration_manager.py` |
| Relationship analysis vs graph engine | `intelligence/relationship_analysis.py`, `intelligence/graph_engine.py` |

## 5. Technical risks
1. Running untrusted code with Docker-socket access (F-19). CRITICAL.
2. Per-tool engineering cost destroying the 1000-tool goal (F-03, F-20). CRITICAL.
3. Workflow semantics decided ad hoc during implementation (F-08, F-09). HIGH.
4. Disk and time cost of mirroring 1000 repositories (F-24, F-25). HIGH.
5. Legal: licenses unknown until verified; redistribution in a public repo (F-31). MEDIUM.

## 6. Recommended fix priorities (documentation and contracts only, before phase 2 code)
1. **Contracts:** define every referenced type in `backend/app/contracts/` (F-01, F-02, F-04). Add `awaiting_approval`, `skipped` and `paused` states.
2. **Manifest v2:** add `capabilities`, a declarative `adapter` (argument template, output parser), `health_check`, `resources` (cpu/mem/timeout/concurrency) and typed IO tied to an IO type registry (F-03, F-20, Capability Registry, Compatibility Matrix).
3. **Workflow spec:** add `manifests/schema/workflow.schema.json` plus an ADR covering parallel and fan-out, conditions, failure policy, approval gates, resume and checkpoints (F-08 to F-10).
4. **Security ADR:** cover Docker socket mitigation and the egress proxy service (F-19, F-21).
5. **Schema v2:** add tables for workflow_steps, approvals, lineage links, tool_versions, raw_results, quarantine and revisions, plus indexes and constraints (F-16 to F-18).
6. **Storage ADR:** decide on the collection storage strategy and disk budget (F-24, F-25).
7. **Build fixes:** fix compose and Dockerfile, packages and the frontend scaffold, and add CI with pytest (F-27 to F-29). Regenerate the file map (F-30).
8. Resolve the overlaps in §4 by assigning a single owner per responsibility in `COMPONENTS_OVERVIEW.md`.

## 7. Verdict

**Not ready for functional implementation.** The skeleton is coherent at the package level, and the storage, network-transparency and secrets models are sound. But four CRITICAL gaps would force rework of the core once code exists:
- undefined cross-component types (F-01);
- no declarative adapter or capability model, which is required for 1000+ tools without core changes (F-03, F-20);
- no workflow definition, persistence or approval model (F-08, Human Approval Gates, Workflow State Persistence);
- the Docker-socket isolation risk (F-19).

Fix priorities 1–4 first (contracts, manifest v2, workflow spec, security ADR). They are design-only changes. Then priority 7 so the stack can actually boot. Only after that, start phase 2 (core).
