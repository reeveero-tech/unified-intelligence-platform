"""
Component: RustRuntime  (runtime/rust_runtime)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Builds/runs Rust tools (cargo build --release).

To be developed in this file:
  - Cargo build
  - Binary execution

Inputs:  RuntimeSpec
Outputs: ProcessOutcome
Connects to: base
Dependencies: asyncio subprocess, docker SDK (docker-py), app.contracts.runtime

Tests required (tests/unit/runtime/test_rust_runtime.py):
  - test_rust_runtime: cargo build
  - test_rust_runtime: binary execution
"""
from __future__ import annotations


class RustRuntime:
    """Implementation target for runtime/rust_runtime. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("runtime/rust_runtime is not implemented yet (phase 1 skeleton)")
