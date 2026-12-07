# Tool Runtime Design
Drivers in `backend/app/runtime/`: python, node, typescript, go, rust, java, dotnet, php, shell, docker, cli, webapp, external_api. Each implements contracts.adapter.RuntimeDriver.
Per-tool environments under `runtime/envs/<tool-id>/` (venvs, node_modules, build outputs) - no global environment forced.
Isolation (`security/tool_isolation.py`): container (default), venv, none (trusted only). Long-running tools supervised by `workers/service_worker`.
