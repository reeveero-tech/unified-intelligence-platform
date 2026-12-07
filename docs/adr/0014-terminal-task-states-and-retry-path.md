# ADR-0014: Terminal task states and the retry path

Status: Accepted (phase 1 implementation)

Context: the phase-0 contract allowed FAILED -> RETRYING, so a "failed" task could later run again, making history ambiguous.
Decision: FAILED, TIMED_OUT, CANCELLED, SUCCEEDED are terminal. A retry is RUNNING -> RETRYING -> QUEUED with attempt+1.
Lease expiry (worker death) is RUNNING -> RETRYING (error_code worker_lost) or FAILED when attempts are exhausted.
Evidence: backend/app/contracts/tasks.py, workers/scheduler_worker/main.py, tests/integration/test_contracts.py.
Supersedes: the transition table of the phase-0 skeleton (ADR-0010 unaffected).
