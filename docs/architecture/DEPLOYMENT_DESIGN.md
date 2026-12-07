# Deployment Design
`docker-compose.yml`: postgres, redis, api, tool-worker, scheduler-worker, frontend. Config: `config/default.yaml` + `.env` (from `.env.example`).
tool-worker mounts the Docker socket to launch tool containers (risk documented; rootless Docker/socket proxy evaluated in phase 2).
No Kubernetes in phase 1 (ADR-0004).
