"""
Component: ReportGeneration  (intelligence/report_generation)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Generates investigation reports (HTML/PDF/JSON) from templates.

To be developed in this file:
  - Templates
  - Exporters

Inputs:  Investigation id
Outputs: Report files
Connects to: storage.file_storage
Dependencies: sqlalchemy, PostgreSQL full-text (tsvector), app.contracts.entities

Tests required (tests/unit/intelligence/test_report_generation.py):
  - test_report_generation: templates
  - test_report_generation: exporters
"""
from __future__ import annotations


class ReportGeneration:
    """Implementation target for intelligence/report_generation. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("intelligence/report_generation is not implemented yet (phase 1 skeleton)")
