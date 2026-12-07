-- SUPERSEDED by backend/app/storage/models.py + backend/alembic (ADR-0016). Kept as phase-0 reference only.
-- Initial logical schema (design reference; Alembic migrations generated from it in phase 2). PostgreSQL 16.
CREATE TABLE users (id uuid PRIMARY KEY, email text UNIQUE NOT NULL, password_hash text NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE sessions (id uuid PRIMARY KEY, user_id uuid REFERENCES users(id), token_hash text NOT NULL, expires_at timestamptz NOT NULL);
CREATE TABLE projects (id uuid PRIMARY KEY, name text NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE cases (id uuid PRIMARY KEY, project_id uuid REFERENCES projects(id), title text NOT NULL, status text NOT NULL);
CREATE TABLE investigations (id uuid PRIMARY KEY, case_id uuid REFERENCES cases(id), title text NOT NULL, status text NOT NULL);
CREATE TABLE tools (id text PRIMARY KEY, manifest jsonb NOT NULL, lifecycle_state text NOT NULL, installed_version text);
CREATE TABLE workflows (id uuid PRIMARY KEY, name text NOT NULL, version int NOT NULL, definition jsonb NOT NULL);
CREATE TABLE runs (id uuid PRIMARY KEY, workflow_id uuid REFERENCES workflows(id), investigation_id uuid REFERENCES investigations(id), state text NOT NULL, submitted_by uuid REFERENCES users(id), created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE task_runs (id uuid PRIMARY KEY, run_id uuid REFERENCES runs(id), tool_id text REFERENCES tools(id), state text NOT NULL, attempt int NOT NULL DEFAULT 1, envelope jsonb NOT NULL, result jsonb, started_at timestamptz, finished_at timestamptz, row_version int NOT NULL DEFAULT 0);
CREATE TABLE entities (id uuid PRIMARY KEY, type text NOT NULL, value text NOT NULL, attributes jsonb NOT NULL DEFAULT '{}', confidence real NOT NULL DEFAULT 1, search tsvector);
CREATE TABLE relationships (id uuid PRIMARY KEY, source_id uuid REFERENCES entities(id), target_id uuid REFERENCES entities(id), type text NOT NULL, confidence real NOT NULL DEFAULT 1);
CREATE TABLE provenance (id uuid PRIMARY KEY, task_run_id uuid REFERENCES task_runs(id), tool_id text, tool_version text, captured_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE evidence (id uuid PRIMARY KEY, investigation_id uuid REFERENCES investigations(id), sha256 text NOT NULL, file_ref text NOT NULL, custody jsonb NOT NULL DEFAULT '[]');
CREATE TABLE secrets (id uuid PRIMARY KEY, name text UNIQUE NOT NULL, ciphertext bytea NOT NULL, key_id text NOT NULL);
CREATE TABLE network_requests (id bigserial PRIMARY KEY, task_run_id uuid, tool_id text, destination text NOT NULL, method text, status int, bytes_out bigint, bytes_in bigint, allowed boolean NOT NULL, at timestamptz NOT NULL DEFAULT now());
CREATE TABLE audit_log (id bigserial PRIMARY KEY, actor_id uuid, action text NOT NULL, target text, payload jsonb, prev_hash text, hash text NOT NULL, at timestamptz NOT NULL DEFAULT now());
