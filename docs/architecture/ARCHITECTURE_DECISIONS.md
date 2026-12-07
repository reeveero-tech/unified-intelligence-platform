# Architecture Decisions

- **ADR-0001 Monorepo** - Single repository holding backend, workers, frontend, manifests, collection, docs. Reason: atomic changes across contracts and consumers; one CI. (`docs/adr/`)
- **ADR-0002 Modular monolith core** - Core is one FastAPI process split into packages under backend/app/<section>. Reason: 1000+ tools do not justify 1000 services; module boundaries via app/contracts. (`docs/adr/`)
- **ADR-0003 Separate worker processes** - Tool execution, scheduling and long-running services run in workers/ processes. Reason: isolation of untrusted tool code and crash containment. (`docs/adr/`)
- **ADR-0004 Docker Compose, no Kubernetes in phase 1** - Single-host deployment. Reason: local-first operation and low operational cost. (`docs/adr/`)
- **ADR-0005 PostgreSQL as the single primary store** - Relational, JSONB (manifests, envelopes), full-text search, recursive CTE graph traversal. Reason: minimal number of storage technologies. (`docs/adr/`)
- **ADR-0006 Redis for queues and cache** - Redis Streams with consumer groups for task queues; same Redis for cache/rate limits. Reason: one dependency covers both. (`docs/adr/`)
- **ADR-0007 No dedicated search/graph DB yet** - PostgreSQL FTS + pg_trgm and CTE graphs first; Elasticsearch/Neo4j/PostGIS only after measured need. (`docs/adr/`)
- **ADR-0008 Docker as default tool isolation** - Tools run in containers by default with per-tool network policy; venv/native only when declared and permitted. (`docs/adr/`)
- **ADR-0009 Adapters, never rewrites** - Original tools stay unmodified in collection/; integration only via adapters and manifests. (`docs/adr/`)
- **ADR-0010 Unified ResultEnvelope** - All tool output passes through ResultEnvelope; tools never call each other directly. (`docs/adr/`)
- **ADR-0011 Envelope encryption for secrets** - AES-256-GCM data keys wrapped by master key from env/file; secrets referenced, never inlined. (`docs/adr/`)
- **ADR-0012 Cytoscape.js for graphs** - Graph UI uses Cytoscape.js fed by graph_engine JSON. (`docs/adr/`)
- **ADR-0013 Network transparency** - Every tool declares destinations with evidence level (default unknown); all egress logged; offline mode blocks egress. (`docs/adr/`)
- **ADR-0014 Terminal task states and retry path** (`docs/adr/0014-...`)
- **ADR-0015 Tool isolation without Docker socket** - refines ADR-0008
- **ADR-0016 ORM models + Alembic as executable schema** - supersedes db/schema.sql

## Open (not yet decided)
- Sandbox hardening beyond Docker (gVisor/Firecracker)
- Workflow DSL format details (YAML vs JSON-only)
- Report PDF engine (WeasyPrint vs headless Chromium)
- Traffic observation method for undeclared egress (proxy vs eBPF)
- Fuzzy entity resolution algorithm
- Backup scheduling and off-site target
- MCP transport priority (stdio vs HTTP)
