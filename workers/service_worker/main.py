"""
Worker process: service_worker
Purpose: Supervises long-running tool services (webapp_runtime), restarts on failure, reports health.
Inputs: Redis Streams / DB state.  Outputs: state transitions, results, events.
Connects: backend/app (imported as library), Redis, PostgreSQL, Docker daemon.
Dependencies: same as backend + docker SDK.
Tests: tests/integration/test_service_worker.py (consume -> execute -> ack, crash recovery via XCLAIM).
Status: SPECIFICATION ONLY.
"""
