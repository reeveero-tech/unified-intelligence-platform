"""
Component: TimelineEngine  (intelligence/timeline_engine)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Builds chronological event timelines from timestamped records.

To be developed in this file:
  - Event extraction
  - Timeline query

Inputs:  Investigation id
Outputs: Timeline events
Connects to: frontend TimelineViewer
Dependencies: sqlalchemy, PostgreSQL full-text (tsvector), app.contracts.entities

Tests required (tests/unit/intelligence/test_timeline_engine.py):
  - test_timeline_engine: event extraction
  - test_timeline_engine: timeline query
"""
from __future__ import annotations


class TimelineEngine:
    """Implementation target for intelligence/timeline_engine. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("intelligence/timeline_engine is not implemented yet (phase 1 skeleton)")
