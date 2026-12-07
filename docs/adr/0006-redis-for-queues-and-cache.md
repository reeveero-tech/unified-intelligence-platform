# ADR-0006: Redis for queues and cache

Status: Accepted (phase 1)

Decision & reason: Redis Streams with consumer groups for task queues; same Redis for cache/rate limits. Reason: one dependency covers both.

Consequences: revisit at phase review; superseding ADRs must reference this one.
