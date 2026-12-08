# openalex.works — OpenAlex HTTP API

An `external_api` tool: no repository, one allowlisted HTTPS endpoint (`api.openalex.org`).

- **Execution**: `http_api` adapter — declared method/query/headers, response mapped by path; the adapter refuses any
  host that is not in `network.declared_destinations` before opening a socket.
- **Inputs**: `search` (string, required), `per_page` (integer, optional).
- **Evidence**: task `f476548a-3845-478d-9f40-e8fd684cbb48` (succeeded, 636 ms, `egress:allowlisted`).
