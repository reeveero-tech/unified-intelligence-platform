# Tool Integration Design
Each tool = original source in `collection/<category>/<id>/` + manifest `manifests/tools/<id>.json` (schema `manifests/schema/tool-manifest.schema.json`) + adapter binding (built-in adapter type or plugin).
Adapter types: cli, http_api, python_package, docker, service, mcp, browser_extension, external_api (`backend/app/integrations/`).
input_mapping/output_mapping translate platform entity types <-> tool-native arguments/outputs. Integration status: not_started -> manifest_only -> adapter_draft -> integrated.
Import procedure: `scripts/import_tool.py` (mirror clone with history, tags, LFS, submodules); never modify originals; patches documented in `patches/`.
