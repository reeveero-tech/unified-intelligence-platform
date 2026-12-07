# System Architecture
Unified Intelligence Platform = modular monolith (backend/app) + worker processes (workers/) + React UI (frontend/) + PostgreSQL + Redis, deployed with Docker Compose.

```
[Browser UI] -> [api_gateway (FastAPI)] -> core | orchestration | tools | data | intelligence | security | network | monitoring
                                    \-> Redis Streams -> [tool_worker] -> runtime drivers -> adapters -> original tools (collection/)
                                                       [scheduler_worker]  [service_worker]
        storage: PostgreSQL (all structured data) + local file store (data/) + Redis (queue/cache)
```
Layers: Contracts (backend/app/contracts) are the only shared types between packages.
