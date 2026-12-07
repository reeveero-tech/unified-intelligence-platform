"""
Component: PhpRuntime  (runtime/php_runtime)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Runs PHP CLI tools with composer deps.

To be developed in this file:
  - Composer install
  - php CLI execution

Inputs:  RuntimeSpec
Outputs: ProcessOutcome
Connects to: base
Dependencies: asyncio subprocess, docker SDK (docker-py), app.contracts.runtime

Tests required (tests/unit/runtime/test_php_runtime.py):
  - test_php_runtime: composer install
  - test_php_runtime: php cli execution
"""
from __future__ import annotations


class PhpRuntime:
    """Implementation target for runtime/php_runtime. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("runtime/php_runtime is not implemented yet (phase 1 skeleton)")
