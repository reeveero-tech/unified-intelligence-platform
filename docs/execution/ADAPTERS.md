# Adapter contract and the four execution shapes

Every adapter implements the lifecycle the execution order requires — `validate → prepare → execute → parse/collect →
cleanup` — through `integrations/base_adapter.py`. `tool_execution_manager.execute` runs those phases in order and
records each one (with its duration) in `ResultEnvelope.lifecycle`, so every task trace shows what the adapter did.

| Adapter | Shape | Runs where | Proof |
|---|---|---|---|
| `cli` | argv → process runtime (`unshare -rn`, rlimits, timeout, cancel) | imported CLI/binary tools | YARA task `000ca69c` (netns) |
| `python` (same runtime, per-tool venv) | interpreter + script in the tool's own venv | python tools | oletools task `a5f2e159` |
| `http_api` | declarative HTTPS request, response mapped by path | in-process, egress allowlist enforced in the adapter | OpenAlex task `83bd695f` (`egress:allowlisted`, 507 ms) |
| `mcp` | stdio JSON-RPC: initialize → initialized → tools/list → tools/call | child process, scrubbed env, netns when no internet | PubMed MCP task `c3c56d98` (`egress:declared`) |
| `service` | start → wait healthy → request → stop, all inside the task's namespace | child process group | `tests/unit/test_service_adapter.py` (real `http.server`) |

## Contract rules that are enforced, not documented

- `validate` checks the manifest input schema **and** the adapter's own template (unknown input in a URL/header is
  refused; a non-https URL or a host outside `network.declared_destinations` is `network_blocked` before any socket).
- An MCP call is validated against the server's published `inputSchema` (missing or unknown arguments → `input_invalid`)
  before the tool runs.
- `cleanup` always runs, including on timeout and cancel; supervised processes are killed by process group.
- Output validation goes through the same `ResultEnvelope`/artifact mapping as `cli`, so downstream orchestration and
  the artifact store do not care which adapter produced the result.
- Long-running `service` tools that need a container still require the container runner; `isolation=container` remains
  refused.

## Adding one

1. Declare the adapter block in a manifest (`manifests/schema/tool-manifest.schema.json`).
2. For `http_api`: `request` (method/url/query/headers/body/timeout), `response` (parser + artifact paths) and an
   optional `health` probe. Any secret header must use `{secret: NAME}` and be declared in `secrets`.
3. For `mcp`: `command`, `tool`, `arguments` (input/literal), optional `env`, `init_timeout_seconds`,
   `call_timeout_seconds`.
4. For `service`: `start`, `port`, `health`, `request`, `stop_timeout_seconds`.
5. Build/verify the tool (`scripts/tool_lifecycle.py`) and run it once through the API; the trace shows the phases.
