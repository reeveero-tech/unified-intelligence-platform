# File Map

Total files: 240

| Path | Purpose |
|---|---|
| `.env.example` | Copy to .env. Never commit real values. |
| `.gitignore` | Ignore runtime data, envs and secrets |
| `ARCHITECTURE_INDEX.json` | Machine-readable index of every file (this file). |
| `ARCHITECTURE_INDEX.json.md` | placeholder |
| `Makefile` | Developer shortcuts |
| `README.md` | Unified Intelligence Platform |
| `backend/Dockerfile` | Backend image: FastAPI core (modular monolith). Phase 2: multi-stage build, non-root user. |
| `backend/alembic/README.md` | Migrations |
| `backend/app/contracts/__init__.py` | Shared technical contracts between components. Every cross-component call uses these types.""" |
| `backend/app/contracts/adapter.py` | Develop: concrete adapters in app/integrations, drivers in app/runtime. |
| `backend/app/contracts/entities.py` | Tests: type catalog uniqueness. |
| `backend/app/contracts/events.py` | Connects: core.event_management, monitoring.system_notifications, core.audit_logging |
| `backend/app/contracts/manifest.py` | Develop: pydantic model generation from the JSON schema; validation helper. |
| `backend/app/contracts/results.py` | Develop: artifact typing registry; size limits; large artifacts by FileRef. |
| `backend/app/contracts/tasks.py` | Develop: serialization to/from Redis Streams; schema versioning. |
| `backend/app/core/__init__.py` | Package: core. See docs/architecture/COMPONENTS_OVERVIEW.md#core. Modules: application, api_gateway, authentication, authorization, user_management, config_mana |
| `backend/app/core/api_gateway.py` | Single HTTP entry: versioned routing (/api/v1), request IDs, rate limits, error envelopes. |
| `backend/app/core/application.py` | Assembles the FastAPI app: lifespan, router mounting, dependency container wiring. |
| `backend/app/core/audit_logging.py` | Append-only audit trail of security-relevant and data-changing actions. |
| `backend/app/core/authentication.py` | Verifies identity: local accounts (argon2 passwords) and session tokens. |
| `backend/app/core/authorization.py` | Role/permission checks (RBAC) scoped per project/case. |
| `backend/app/core/case_management.py` | Cases inside projects; status, assignees, tags. |
| `backend/app/core/config_manager.py` | Layered configuration: defaults < config/*.yaml < env vars; typed settings. |
| `backend/app/core/event_management.py` | In-process event bus + Redis Streams bridge for cross-process events. |
| `backend/app/core/investigation_management.py` | Investigations: the analytic unit linking tasks, entities, evidence, notes. |
| `backend/app/core/project_management.py` | Projects = top-level workspace grouping cases, tools and workflows. |
| `backend/app/core/user_management.py` | CRUD for users, roles and memberships. |
| `backend/app/data/__init__.py` | Package: data. See docs/architecture/COMPONENTS_OVERVIEW.md#data. Modules: ingestion, normalization, validation, transformation, entity_extraction, entity_resol |
| `backend/app/data/deduplication.py` | Exact and fuzzy dedup of records and artifacts (content hashes). |
| `backend/app/data/entity_extraction.py` | Extracts typed entities (person, username, email, phone, domain, IP, location, image) from records. |
| `backend/app/data/entity_resolution.py` | Merges candidates into canonical entities with confidence scores. |
| `backend/app/data/ingestion.py` | Entry point for all data entering the analytic store (tool results, uploads, extension pushes). |
| `backend/app/data/normalization.py` | Normalizes values (emails, phones E.164, URLs, usernames, timestamps UTC). |
| `backend/app/data/provenance.py` | Tracks origin of every datum: tool, version, run, input, timestamp. |
| `backend/app/data/relationship_detection.py` | Derives relationships between entities from co-occurrence and tool semantics. |
| `backend/app/data/transformation.py` | Declarative transforms between record shapes. |
| `backend/app/data/validation.py` | Schema validation of normalized records; quarantines invalid data. |
| `backend/app/data/versioning.py` | Versioned entity/record history (append-only revisions). |
| `backend/app/integrations/__init__.py` | Package: integrations. See docs/architecture/COMPONENTS_OVERVIEW.md#integrations. Modules: cli_adapter, http_api_adapter, python_package_adapter, docker_adapter |
| `backend/app/integrations/browser_extension_integration.py` | Receives data pushed from companion browser extensions via authenticated endpoint. |
| `backend/app/integrations/cli_adapter.py` | Maps tool inputs to CLI arguments and parses stdout/files into outputs. |
| `backend/app/integrations/docker_adapter.py` | Adapter for container-packaged tools (mounts, args, output volume). |
| `backend/app/integrations/external_service_connectors.py` | Connectors for third-party APIs declared in manifests (auth, quotas). |
| `backend/app/integrations/http_api_adapter.py` | Adapter for tools exposing HTTP APIs (local services or remote). |
| `backend/app/integrations/input_mapping.py` | Maps platform-typed inputs (entity types) to tool-native inputs. |
| `backend/app/integrations/integration_registry.py` | Registry of adapter types and their capabilities. |
| `backend/app/integrations/mcp_integration.py` | Model Context Protocol client: exposes MCP servers' tools as platform tools. |
| `backend/app/integrations/output_mapping.py` | Maps tool-native outputs into ResultEnvelope artifacts and entity candidates. |
| `backend/app/integrations/python_package_adapter.py` | Calls Python-library tools in their venv through a JSON stdin/stdout shim. |
| `backend/app/integrations/service_adapter.py` | Adapter for continuously running services (submit job, poll status). |
| `backend/app/intelligence/__init__.py` | Package: intelligence. See docs/architecture/COMPONENTS_OVERVIEW.md#intelligence. Modules: search_engine, entity_management, identity_analysis, relationship_ana |
| `backend/app/intelligence/entity_management.py` | Entity CRUD, tagging, notes, analyst overrides. |
| `backend/app/intelligence/evidence_management.py` | Evidence items with hashes, chain of custody, and attachments. |
| `backend/app/intelligence/geospatial_analysis.py` | Location entities, bounding-box/radius queries (PostGIS deferred until needed). |
| `backend/app/intelligence/graph_engine.py` | Graph projection over PostgreSQL relationship tables, serialized for Cytoscape.js. |
| `backend/app/intelligence/identity_analysis.py` | Groups identifiers (usernames, emails, phones) into identity clusters. |
| `backend/app/intelligence/image_metadata_analysis.py` | Extracts EXIF/XMP metadata and hashes from images. |
| `backend/app/intelligence/relationship_analysis.py` | Queries over relationships: paths, neighborhoods, centrality. |
| `backend/app/intelligence/report_generation.py` | Generates investigation reports (HTML/PDF/JSON) from templates. |
| `backend/app/intelligence/search_engine.py` | Unified search across entities, results, evidence using PostgreSQL full-text + trigram. |
| `backend/app/intelligence/timeline_engine.py` | Builds chronological event timelines from timestamped records. |
| `backend/app/main.py` | Entry point: `uvicorn app.main:app`. Will call core.application.create_app() in phase 2. |
| `backend/app/monitoring/__init__.py` | Package: monitoring. See docs/architecture/COMPONENTS_OVERVIEW.md#monitoring. Modules: application_logging, tool_logging, task_monitoring, resource_monitoring,  |
| `backend/app/monitoring/application_logging.py` | Structured JSON logging configuration. |
| `backend/app/monitoring/cpu_monitoring.py` | Host and per-container CPU usage. |
| `backend/app/monitoring/disk_monitoring.py` | Disk usage of data/, collection/, runtime/envs; quota alerts. |
| `backend/app/monitoring/error_tracking.py` | Error aggregation and grouping (local, no external SaaS by default). |
| `backend/app/monitoring/memory_monitoring.py` | Host and per-container memory usage. |
| `backend/app/monitoring/performance_monitoring.py` | Request/task latency metrics. |
| `backend/app/monitoring/resource_monitoring.py` | Aggregates CPU, memory and disk metrics. |
| `backend/app/monitoring/service_health.py` | Health endpoint aggregating DB, Redis, workers, tools. |
| `backend/app/monitoring/system_notifications.py` | In-app notifications (task finished, health alerts). |
| `backend/app/monitoring/task_monitoring.py` | Live task state feed for UI (SSE/WebSocket). |
| `backend/app/monitoring/tool_logging.py` | Captures and stores tool stdout/stderr per task run. |
| `backend/app/network/__init__.py` | Package: network. See docs/architecture/COMPONENTS_OVERVIEW.md#network. Modules: network_manager, http_client_manager, proxy_configuration, dns_configuration, e |
| `backend/app/network/connection_monitoring.py` | Monitors reachability of declared external destinations. |
| `backend/app/network/connectivity_modes.py` | Offline / Online / Local-first modes; offline blocks all egress. |
| `backend/app/network/dns_configuration.py` | DNS resolver settings for platform and containers. |
| `backend/app/network/external_api_manager.py` | Registry of external APIs, keys (secret refs), quotas. |
| `backend/app/network/external_service_authentication.py` | Auth flows for external services (API keys, OAuth tokens) via secret refs. |
| `backend/app/network/http_client_manager.py` | Shared httpx clients with proxies, timeouts and logging hooks. |
| `backend/app/network/network_manager.py` | Central policy point for all outbound traffic from platform and tools. |
| `backend/app/network/network_request_logging.py` | Logs every outbound request: tool, destination, bytes, status. |
| `backend/app/network/proxy_configuration.py` | Proxy profiles (HTTP/SOCKS, per-tool assignment). |
| `backend/app/orchestration/__init__.py` | Package: orchestration. See docs/architecture/COMPONENTS_OVERVIEW.md#orchestration. Modules: orchestrator, workflow_engine, workflow_designer, task_scheduler, t |
| `backend/app/orchestration/cancellation_manager.py` | User/system cancellation of runs and tasks, propagated to workers. |
| `backend/app/orchestration/dependency_execution.py` | Dependency-aware readiness: a step runs only when its upstream outputs exist. |
| `backend/app/orchestration/execution_state_manager.py` | Authoritative task/run state machine persisted in PostgreSQL. |
| `backend/app/orchestration/inter_tool_communication.py` | Typed data handoff between tools via ResultEnvelope artifacts (no direct tool-to-tool calls). |
| `backend/app/orchestration/job_dispatcher.py` | Picks ready tasks and routes them to the right queue/worker pool. |
| `backend/app/orchestration/orchestrator.py` | Central coordinator: accepts run requests, expands workflows into task graphs, drives them to completion. |
| `backend/app/orchestration/parallel_execution_manager.py` | Concurrency limits globally, per tool and per run. |
| `backend/app/orchestration/result_routing.py` | Routes ToolResult outputs to storage, data pipeline and downstream step inputs. |
| `backend/app/orchestration/retry_manager.py` | Retry policies (max attempts, backoff, retryable error classes). |
| `backend/app/orchestration/task_queue_manager.py` | Redis Streams queues per runtime class with consumer groups. |
| `backend/app/orchestration/task_scheduler.py` | Time-based triggers (cron/one-off) that submit runs. |
| `backend/app/orchestration/timeout_manager.py` | Enforces per-task deadlines; signals workers to kill. |
| `backend/app/orchestration/workflow_designer.py` | Backend for the UI designer: validate/save/version workflow definitions. |
| `backend/app/orchestration/workflow_engine.py` | Interprets workflow definitions (DAG of steps with input bindings). |
| `backend/app/runtime/__init__.py` | Package: runtime. See docs/architecture/COMPONENTS_OVERVIEW.md#runtime. Modules: base, python_runtime, node_runtime, typescript_runtime, go_runtime, rust_runtim |
| `backend/app/runtime/base.py` | Abstract runtime driver contract implementation helpers (process spawn, IO capture, limits). |
| `backend/app/runtime/cli_runtime.py` | Generic binary CLI execution for prebuilt tools. |
| `backend/app/runtime/docker_runtime.py` | Runs tools as containers (default isolation boundary). |
| `backend/app/runtime/dotnet_runtime.py` | Runs .NET tools (dotnet run / published binaries). |
| `backend/app/runtime/external_api_runtime.py` | Executes calls against external APIs (no local process). |
| `backend/app/runtime/go_runtime.py` | Builds/runs Go tools (go build into per-tool bin). |
| `backend/app/runtime/java_runtime.py` | Runs Java tools (JAR / Maven / Gradle builds). |
| `backend/app/runtime/node_runtime.py` | Runs Node.js tools with per-tool node_modules. |
| `backend/app/runtime/php_runtime.py` | Runs PHP CLI tools with composer deps. |
| `backend/app/runtime/python_runtime.py` | Runs Python tools inside per-tool virtualenvs. |
| `backend/app/runtime/rust_runtime.py` | Builds/runs Rust tools (cargo build --release). |
| `backend/app/runtime/shell_runtime.py` | Runs shell scripts with restricted environment. |
| `backend/app/runtime/typescript_runtime.py` | Runs TypeScript tools via compiled output or tsx. |
| `backend/app/runtime/webapp_runtime.py` | Manages long-running web tools (start, port allocation, proxy link). |
| `backend/app/security/__init__.py` | Package: security. See docs/architecture/COMPONENTS_OVERVIEW.md#security. Modules: secrets_manager, encryption_manager, credential_storage, key_management, acce |
| `backend/app/security/access_control.py` | Permission catalog and role definitions. |
| `backend/app/security/credential_storage.py` | Encrypted storage table for credentials. |
| `backend/app/security/encryption_manager.py` | Envelope encryption (AES-256-GCM data keys wrapped by master key). |
| `backend/app/security/execution_permissions.py` | Who may run which tools with which inputs/secrets. |
| `backend/app/security/key_management.py` | Master key loading (env/file), rotation, backup escrow. |
| `backend/app/security/network_access_policies.py` | Per-tool egress allowlists derived from manifest network section. |
| `backend/app/security/secrets_manager.py` | Secret references and resolution; secrets never stored in plaintext or in repo. |
| `backend/app/security/security_audit.py` | Security-specific audit (logins, secret access, policy changes). |
| `backend/app/security/session_management.py` | Session tokens (opaque, hashed in DB), expiry, revocation. |
| `backend/app/security/tool_isolation.py` | Isolation levels: container (default), venv+restricted env, none (trusted). |
| `backend/app/storage/__init__.py` | Package: storage. See docs/architecture/COMPONENTS_OVERVIEW.md#storage. Modules: database, file_storage, evidence_storage, investigation_storage, tool_results_s |
| `backend/app/storage/backup_system.py` | pg_dump + file store snapshot + encrypted secrets export. |
| `backend/app/storage/cache.py` | Redis cache helpers with namespaced keys and TTLs. |
| `backend/app/storage/database.py` | Async SQLAlchemy engine/session factory for PostgreSQL; migrations via Alembic. |
| `backend/app/storage/evidence_storage.py` | Write-once evidence store with hash verification. |
| `backend/app/storage/file_storage.py` | Content-addressed local file store (sha256 paths) under data/files. |
| `backend/app/storage/investigation_storage.py` | Repositories for projects/cases/investigations tables. |
| `backend/app/storage/recovery_system.py` | Restore from backup archives with verification. |
| `backend/app/storage/search_index.py` | Maintains PostgreSQL FTS columns/indexes; external engine deferred (ADR-0007). |
| `backend/app/storage/tool_results_storage.py` | Stores raw tool outputs (stdout, files) linked to task_runs. |
| `backend/app/tools/__init__.py` | Package: tools. See docs/architecture/COMPONENTS_OVERVIEW.md#tools. Modules: tool_registry, tool_catalog, plugin_manager, adapter_framework, tool_lifecycle_mana |
| `backend/app/tools/adapter_framework.py` | Base classes and lifecycle for adapters implementing contracts.adapter.ToolAdapter. |
| `backend/app/tools/plugin_manager.py` | Discovers adapter plugins (Python entry points) and binds them to tools. |
| `backend/app/tools/tool_catalog.py` | Searchable catalog for UI: categories, capabilities, status. |
| `backend/app/tools/tool_configuration_manager.py` | Per-tool configuration and secret bindings (references, never plaintext). |
| `backend/app/tools/tool_dependency_resolver.py` | Resolves system/runtime dependencies and detects conflicts. |
| `backend/app/tools/tool_execution_manager.py` | Turns a TaskEnvelope into a runtime invocation through the bound adapter. |
| `backend/app/tools/tool_health_checker.py` | Runs manifest-declared health checks (version cmd, HTTP ping, container status). |
| `backend/app/tools/tool_installation_manager.py` | Installs a tool per manifest install method (pip/venv, npm, docker build/pull, binary, git). |
| `backend/app/tools/tool_lifecycle_manager.py` | Lifecycle states: registered→installed→verified→enabled→disabled→removed. |
| `backend/app/tools/tool_registry.py` | Authoritative registry of installed tools loaded from manifests/. |
| `backend/app/tools/tool_update_manager.py` | Checks upstream for new versions and performs controlled updates with rollback. |
| `backend/app/tools/tool_version_manager.py` | Tracks installed versions, pins, and source provenance (commit/tag). |
| `backend/pyproject.toml` | Backend package definition (Python 3.12, FastAPI). Dependencies pinned in phase 2. |
| `collection/README.md` | collection/ |
| `collection/artificial-intelligence/README.md` | collection/artificial-intelligence |
| `collection/automation/README.md` | collection/automation |
| `collection/cameras/README.md` | collection/cameras |
| `collection/darknet/README.md` | collection/darknet |
| `collection/device-security/README.md` | collection/device-security |
| `collection/email/README.md` | collection/email |
| `collection/identity/README.md` | collection/identity |
| `collection/image-analysis/README.md` | collection/image-analysis |
| `collection/intelligence-platforms/README.md` | collection/intelligence-platforms |
| `collection/mcp/README.md` | collection/mcp |
| `collection/network-security/README.md` | collection/network-security |
| `collection/osint/README.md` | collection/osint |
| `collection/other/README.md` | collection/other |
| `collection/phones/README.md` | collection/phones |
| `collection/social/README.md` | collection/social |
| `collection/usernames/README.md` | collection/usernames |
| `collection/video-streaming/README.md` | collection/video-streaming |
| `collection/web-crawling/README.md` | collection/web-crawling |
| `config/default.yaml` | Default platform configuration (lowest precedence; overridden by env vars UIP_*). Loaded by core/config_manager. |
| `db/schema.sql` | Initial logical schema (design reference; Alembic migrations generated from it in phase 2). PostgreSQL 16. |
| `docker-compose.yml` | Local deployment (single host, no Kubernetes - ADR-0004). Services: api, tool-worker, scheduler-worker, frontend, postgres, redis. |
| `docs/adr/0001-monorepo.md` | ADR-0001: Monorepo |
| `docs/adr/0002-modular-monolith-core.md` | ADR-0002: Modular monolith core |
| `docs/adr/0003-separate-worker-processes.md` | ADR-0003: Separate worker processes |
| `docs/adr/0004-docker-compose-no-kubernetes-in-phase-1.md` | ADR-0004: Docker Compose, no Kubernetes in phase 1 |
| `docs/adr/0005-postgresql-as-the-single-primary-store.md` | ADR-0005: PostgreSQL as the single primary store |
| `docs/adr/0006-redis-for-queues-and-cache.md` | ADR-0006: Redis for queues and cache |
| `docs/adr/0007-no-dedicated-search-graph-db-yet.md` | ADR-0007: No dedicated search/graph DB yet |
| `docs/adr/0008-docker-as-default-tool-isolation.md` | ADR-0008: Docker as default tool isolation |
| `docs/adr/0009-adapters-never-rewrites.md` | ADR-0009: Adapters, never rewrites |
| `docs/adr/0010-unified-resultenvelope.md` | ADR-0010: Unified ResultEnvelope |
| `docs/adr/0011-envelope-encryption-for-secrets.md` | ADR-0011: Envelope encryption for secrets |
| `docs/adr/0012-cytoscape.js-for-graphs.md` | ADR-0012: Cytoscape.js for graphs |
| `docs/adr/0013-network-transparency.md` | ADR-0013: Network transparency |
| `docs/architecture/ARCHITECTURE_DECISIONS.md` | Architecture Decisions |
| `docs/architecture/BACKUP_AND_RECOVERY.md` | Backup and Recovery |
| `docs/architecture/COMPONENTS_OVERVIEW.md` | One section per package in `backend/app/`. Each module file contains its full spec header. |
| `docs/architecture/COMPONENT_INTERACTIONS.md` | / From / To / Via / |
| `docs/architecture/DATABASE_DESIGN.md` | Database Design |
| `docs/architecture/DATA_FLOW.md` | Data Flow |
| `docs/architecture/DEPLOYMENT_DESIGN.md` | Deployment Design |
| `docs/architecture/FILE_MAP.md` | Human-readable map of every file. |
| `docs/architecture/IMPLEMENTATION_ROADMAP.md` | Implementation Roadmap |
| `docs/architecture/NETWORK_DESIGN.md` | Network Design |
| `docs/architecture/ORCHESTRATION_DESIGN.md` | Orchestration Design |
| `docs/architecture/SECURITY_DESIGN.md` | Security Design |
| `docs/architecture/SYSTEM_ARCHITECTURE.md` | System Architecture |
| `docs/architecture/TOOL_INTEGRATION_DESIGN.md` | Tool Integration Design |
| `docs/architecture/TOOL_RUNTIME_DESIGN.md` | Tool Runtime Design |
| `frontend/package.json` | name": "uip-frontend", |
| `frontend/package.json.md` | frontend/package.json (sidecar) |
| `frontend/src/App.tsx` | App shell: router + navigation for all pages in src/pages. Develop: react-router routes, layout, auth guard. |
| `frontend/src/api/client.ts` | API client: typed fetch wrapper for /api/v1 with ApiEnvelope unwrapping and auth session cookie. |
| `frontend/src/components/graph/CytoscapeGraph.tsx` | Develop: layouts (cose, breadthfirst), expand-neighborhood on click, styling per entity type. |
| `frontend/src/pages/Dashboard.tsx` | System overview: runs, health, recent investigations. |
| `frontend/src/pages/EntityExplorer.tsx` | Search/filter entities, merge/split. |
| `frontend/src/pages/EvidenceViewer.tsx` | Evidence items with hashes and custody log. |
| `frontend/src/pages/IntegrationSettings.tsx` | Adapters, MCP servers, external APIs. |
| `frontend/src/pages/InteractiveGraph.tsx` | Cytoscape.js relationship graph. |
| `frontend/src/pages/InvestigationWorkspace.tsx` | Investigation home: tasks, entities, evidence, notes. |
| `frontend/src/pages/LogsViewer.tsx` | Application, tool and network logs. |
| `frontend/src/pages/ProjectCatalog.tsx` | Browse the collection/ catalog by category and source type. |
| `frontend/src/pages/ReportsCenter.tsx` | Generate and download reports. |
| `frontend/src/pages/ResultsViewer.tsx` | View ResultEnvelopes and raw outputs. |
| `frontend/src/pages/SecuritySettings.tsx` | Users, roles, secrets (refs), network policies. |
| `frontend/src/pages/SystemSettings.tsx` | General settings, connectivity mode. |
| `frontend/src/pages/TaskMonitor.tsx` | Live task/run states via SSE. |
| `frontend/src/pages/TimelineViewer.tsx` | Chronological events of an investigation. |
| `frontend/src/pages/ToolCenter.tsx` | Install/enable/configure tools; health and versions. |
| `frontend/src/pages/WorkflowDesigner.tsx` | Visual DAG editor for workflows (step palette from catalog). |
| `manifests/schema/tool-manifest.schema.json` | $id": "uip/tool-manifest.schema.json", |
| `manifests/schema/tool-manifest.schema.json.md` | tool-manifest.schema.json (sidecar) |
| `manifests/tools/README.md` | manifests/tools/ |
| `patches/README.md` | patches/ |
| `scripts/generate_file_map.py` | Regenerate docs/architecture/FILE_MAP.md and ARCHITECTURE_INDEX.json from the file tree and header docstrings. |
| `scripts/import_tool.py` | Import one tool: git clone --mirror (history, tags), git lfs fetch --all, submodule update --recursive, checkout into collection/<category>/<id>, create draft manifest. |
| `scripts/index_sources.py` | Parse sources/input-sources.md, normalize URLs (lowercase host, strip .git/trailing slash), classify source type by URL pattern + registry lookups, detect duplicates, write sources/source-index.json. Unverifiable facts left null. |
| `scripts/scan_secrets.py` | Scan imported sources for exposed credentials (gitleaks-style patterns); report findings, store any needed secrets encrypted via security.secrets_manager, never commit plaintext. |
| `scripts/validate_manifests.py` | Validate all manifests/tools/*.json against the schema; used in CI. |
| `sources/README.md` | sources/ |
| `sources/input-sources.md` | Input sources |
| `sources/source-index.schema.json` | title": "Source Index", |
| `sources/source-index.schema.json.md` | source-index.schema.json (sidecar) |
| `tests/structural/test_file_map.py` | Structural test: every file listed in ARCHITECTURE_INDEX.json exists, and every repo file is listed.""" |
| `tests/structural/test_headers.py` | Structural test: every source file starts with a descriptive header (docstring/comment). Every JSON file has a .md sidecar.""" |
| `tests/structural/test_json_valid.py` | Structural test: all JSON files parse.""" |
| `tests/structural/test_manifest_schema.py` | Structural test: manifest JSON schema required fields == contracts.manifest.REQUIRED_FIELDS.""" |
| `workers/scheduler_worker/main.py` | Evaluates schedules (orchestration.task_scheduler) and submits runs; runs timeout sweeper. |
| `workers/service_worker/main.py` | Supervises long-running tool services (webapp_runtime), restarts on failure, reports health. |
| `workers/tool_worker/main.py` | Consumes TaskEnvelopes from Redis Streams, runs tools via tool_execution_manager, writes ResultEnvelopes, emits state events. Separate process for isolation. |
