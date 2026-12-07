"""
Component: CliAdapter  (integrations/cli_adapter)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Maps tool inputs to CLI arguments and parses stdout/files into outputs.

To be developed in this file:
  - Argument templating
  - Output parsers (json, lines, regex, file)

Inputs:  TaskEnvelope
Outputs: ToolResult
Connects to: runtime, output_mapping
Dependencies: httpx, docker SDK, app.contracts.adapter, app.contracts.results

Tests required (tests/unit/integrations/test_cli_adapter.py):
  - test_cli_adapter: argument templating
  - test_cli_adapter: output parsers (json, lines, regex, file)
"""
from __future__ import annotations


class CliAdapter:
    """Implementation target for integrations/cli_adapter. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("integrations/cli_adapter is not implemented yet (phase 1 skeleton)")
