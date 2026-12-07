"""
Component: Orchestrator  (orchestration/orchestrator)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Central coordinator: accepts run requests, expands workflows into task graphs, drives them to completion.

To be developed in this file:
  - Run submission
  - Graph expansion
  - Completion detection

Inputs:  RunRequest
Outputs: Run state
Connects to: workflow_engine, dispatcher, state_manager
Dependencies: redis (streams), sqlalchemy, app.contracts.tasks, app.contracts.events

Tests required (tests/unit/orchestration/test_orchestrator.py):
  - test_orchestrator: run submission
  - test_orchestrator: graph expansion
  - test_orchestrator: completion detection
"""
from __future__ import annotations


class Orchestrator:
    """Implementation target for orchestration/orchestrator. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("orchestration/orchestrator is not implemented yet (phase 1 skeleton)")
