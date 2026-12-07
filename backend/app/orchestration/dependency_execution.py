"""
Component: DependencyExecution  (orchestration/dependency_execution)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Dependency-aware readiness: a step runs only when its upstream outputs exist.

To be developed in this file:
  - Topological readiness
  - Failure propagation policy

Inputs:  TaskGraph, state
Outputs: Ready set
Connects to: workflow_engine, job_dispatcher
Dependencies: redis (streams), sqlalchemy, app.contracts.tasks, app.contracts.events

Tests required (tests/unit/orchestration/test_dependency_execution.py):
  - test_dependency_execution: topological readiness
  - test_dependency_execution: failure propagation policy
"""
from __future__ import annotations


class DependencyExecution:
    """Implementation target for orchestration/dependency_execution. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("orchestration/dependency_execution is not implemented yet (phase 1 skeleton)")
