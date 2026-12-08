# andybrandt.mcp-simple-pubmed — MCP server (stdio)

Imported from `github.com/andybrandt/mcp-simple-pubmed` at commit `18cb28b8` (MIT) into a per-tool virtualenv.

- **Execution**: `mcp` adapter over stdio JSON-RPC — initialize → notifications/initialized → tools/list →
  tools/call, with arguments checked against the server's own `inputSchema` before the call.
- **Inputs**: `query` (string, required), `max_results` (integer, optional).
- **Network**: NCBI E-utilities (declared); `PUBMED_EMAIL` is a required contact value (declared env, not a secret).
- **Evidence**: `docs/evidence/builds/andybrandt.mcp-simple-pubmed.json`.
