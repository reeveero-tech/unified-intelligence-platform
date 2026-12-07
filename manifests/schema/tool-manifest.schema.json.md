# tool-manifest.schema.json (sidecar)

JSON Schema (2020-12) for one manifest per tool at `manifests/tools/<id>.json`. Covers every required field: id, name, source (origin, repository_url, type), license (SPDX + verified flag - unknown licenses stay null, never guessed), version, language, install, run (runtime, isolation, long_running for services), dependencies, system_requirements, interface (CLI/API/Docker/service/package/extension/MCP), inputs, outputs, network (declared destinations + evidence level; `unknown` by default - no assumption a tool phones home), api_requirements, secrets (names only, never values), status (integration/runtime/verification), last_updated.
Mirrored by `backend/app/contracts/manifest.py`. Validated by `tests/structural/test_manifest_schema.py`.
