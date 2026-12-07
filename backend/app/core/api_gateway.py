"""
Component: ApiGateway  (core/api_gateway)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Single HTTP entry: versioned routing (/api/v1), request IDs, rate limits, error envelopes.

To be developed in this file:
  - Versioned routers
  - Request-ID middleware
  - Uniform error envelope
  - Rate limiting via Redis

Inputs:  HTTP requests
Outputs: HTTP responses (ApiEnvelope)
Connects to: authentication, authorization, audit_logging
Dependencies: fastapi, sqlalchemy[asyncio], asyncpg, pydantic, app.contracts

Tests required (tests/unit/core/test_api_gateway.py):
  - test_api_gateway: versioned routers
  - test_api_gateway: request-id middleware
  - test_api_gateway: uniform error envelope
  - test_api_gateway: rate limiting via redis
"""
from __future__ import annotations


class ApiGateway:
    """Implementation target for core/api_gateway. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("core/api_gateway is not implemented yet (phase 1 skeleton)")
