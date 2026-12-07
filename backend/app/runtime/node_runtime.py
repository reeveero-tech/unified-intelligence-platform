"""
Component: NodeRuntime  (runtime/node_runtime)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Runs Node.js tools with per-tool node_modules.

To be developed in this file:
  - Node version selection
  - npm/npx invocation

Inputs:  RuntimeSpec
Outputs: ProcessOutcome
Connects to: base
Dependencies: asyncio subprocess, docker SDK (docker-py), app.contracts.runtime

Tests required (tests/unit/runtime/test_node_runtime.py):
  - test_node_runtime: node version selection
  - test_node_runtime: npm/npx invocation
"""
from __future__ import annotations


class NodeRuntime:
    """Implementation target for runtime/node_runtime. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("runtime/node_runtime is not implemented yet (phase 1 skeleton)")
