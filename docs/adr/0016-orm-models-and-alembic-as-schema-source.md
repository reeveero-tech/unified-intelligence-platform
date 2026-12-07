# ADR-0016: ORM models + Alembic migrations are the executable schema

Status: Accepted (phase 1)

Decision: backend/app/storage/models.py is the schema source; migrations in backend/alembic/versions are generated from
it, reviewed, and applied with `alembic upgrade head` (api container start). db/schema.sql is kept only as the phase-0
reference and is superseded. Downgrade to base is tested (tests/integration/test_migrations.py).
