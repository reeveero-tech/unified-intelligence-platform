> **CURRENT STATUS (2026-12-07).** Phase 1 delivered API/auth, DB, queue, workers and recovery (originally planned for phases 2-3).
> Phase 2 remediation delivered: bounded output, venv refusal, unified retry, seccomp hardening, workflow engine core,
> egress proxy component, source import pipeline. Open: hardened runner (gates all imported tools), proxy wiring,
> scoped secrets + rotation, workflow persistence/API/UI, dependency install + vuln scan, remaining UI pages.
> The phases below are the original plan, kept for reference.

# Implementation Roadmap
- Phase 1 (this): skeleton, specs, contracts, schemas, structural tests. DONE.
- Phase 2: core (config, DB, auth, projects/cases/investigations), api_gateway, audit, events; Alembic migrations.
- Phase 3: orchestration + tool_worker + docker/python/cli runtimes + cli adapter; Task Monitor UI.
- Phase 4: source indexing (needs sources/input-sources.md), import pipeline, first 10-20 tools end to end.
- Phase 5: data pipeline, entities, graph, timeline, search; Entity Explorer/Graph/Timeline UI.
- Phase 6: network policies + logging, secrets, backups; remaining runtimes/adapters; scale imports in batches.
