"""
Worker process: scheduler_worker
Purpose: Evaluates schedules (orchestration.task_scheduler) and submits runs; runs timeout sweeper.
Inputs: Redis Streams / DB state.  Outputs: state transitions, results, events.
Connects: backend/app (imported as library), Redis, PostgreSQL, Docker daemon.
Dependencies: same as backend + docker SDK.
Tests: tests/integration/test_scheduler_worker.py (consume -> execute -> ack, crash recovery via XCLAIM).
Status: SPECIFICATION ONLY.
"""
