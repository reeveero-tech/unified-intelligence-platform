# /health and /ready — what each one proves

`/health` answers one question: **is this API process alive?** It returns `{"status": "ok"}` and nothing else.

`/ready` answers a narrower question than "can the platform run tools": **is the control plane ready, and what
workers can it see?**

```json
{
  "ready": true,
  "scope": "control_plane",
  "checks": {
    "database": "ok",
    "migrations": "ok",
    "redis": "ok",
    "consumer_group": "ok",
    "workers": {"alive": ["tool-worker-…-42"], "status": "ok", "required": true}
  }
}
```

| Field | Meaning |
|---|---|
| `database`, `migrations`, `redis` | PostgreSQL reachable; schema at the Alembic head; Redis reachable |
| `consumer_group` | the configured task consumer group exists on the task stream |
| `workers.alive` | worker ids with a live `uip:workers:<id>` heartbeat (TTL 15s) — an observation, not a probe of each worker |
| `workers.required` | whether `UIP_READY_REQUIRE_WORKERS` is on |

**Gating.** By default (`UIP_READY_REQUIRE_WORKERS=false`) `ready` reflects the control plane only, because
readiness is asked before workers have started. With `UIP_READY_REQUIRE_WORKERS=true` (docker compose sets it),
`ready` is false unless at least one worker heartbeat is live **and** the consumer group exists — so a passing
compose smoke check proves workers are running, not just that the API answers.

**What it never proves:** that any imported project is runnable, that an adapter or manifest works, that a worker
can process a given task, or that mirror storage is durable. Those are separate checks with their own evidence
(`COMPONENT_CATALOG.json` carries `ready_external`, which stays `0` until an adapter passes its own tests).
