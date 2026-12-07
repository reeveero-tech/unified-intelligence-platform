"""
Component: OutputMapping  (integrations/output_mapping)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Maps tool-native outputs into ResultEnvelope artifacts and entity candidates.

To be developed in this file:
  - Mapping DSL
  - Artifact typing

Inputs:  Raw output
Outputs: ResultEnvelope
Connects to: data.normalization
Dependencies: httpx, docker SDK, app.contracts.adapter, app.contracts.results

Tests required (tests/unit/integrations/test_output_mapping.py):
  - test_output_mapping: mapping dsl
  - test_output_mapping: artifact typing
"""
from __future__ import annotations


class OutputMapping:
    """Implementation target for integrations/output_mapping. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("integrations/output_mapping is not implemented yet (phase 1 skeleton)")
