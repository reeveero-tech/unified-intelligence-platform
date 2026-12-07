# Database Design
Single PostgreSQL 16 database; schema reference in `db/schema.sql`, migrations via Alembic (`backend/alembic/`).
Tables: users, sessions, projects, cases, investigations, tools, workflows, runs, task_runs, entities, relationships, provenance, evidence, secrets, network_requests, audit_log.
JSONB for manifests/envelopes; tsvector + pg_trgm for search; recursive CTEs for graph traversal. Redis holds only transient data (queues, cache).
Files: content-addressed under `data/files`, evidence under `data/evidence` (write-once).
