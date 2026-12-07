"""
Worker process: tool_worker
Purpose: Consumes TaskEnvelopes from Redis Streams, runs tools via tool_execution_manager, writes ResultEnvelopes, emits state events. Separate process for isolation.
Inputs: Redis Streams / DB state.  Outputs: state transitions, results, events.
Connects: backend/app (imported as library), Redis, PostgreSQL, Docker daemon.
Dependencies: same as backend + docker SDK.
Tests: tests/integration/test_tool_worker.py (consume -> execute -> ack, crash recovery via XCLAIM).
Status: SPECIFICATION ONLY.
"""
