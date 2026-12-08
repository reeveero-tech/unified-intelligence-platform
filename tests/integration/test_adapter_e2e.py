"""End-to-end readiness for the new adapter types: a real MCP server and a real HTTP API through the platform.

Gated on the tool being built on this host (`docs/evidence/builds/<tool>.json`) and on the network being reachable;
CI without the venv still runs every other gate. Locally:
  UIP_RUNTIME_DIR=/path/runtime python -m pytest tests/integration/test_adapter_e2e.py
"""
import json
import os
from pathlib import Path

import pytest

from workers.tool_worker.main import run_once

RUNTIME = Path(os.environ.get("UIP_RUNTIME_DIR", Path(__file__).resolve().parents[2] / "runtime"))
BUILDS = Path(__file__).resolve().parents[2] / "docs" / "evidence" / "builds"


def built(tool: str, entry: str) -> bool:
    ev = BUILDS / f"{tool}.json"
    return ev.exists() and (RUNTIME / entry).exists()


MCP = pytest.mark.skipif(not built("andybrandt.mcp-simple-pubmed", "envs/andybrandt.mcp-simple-pubmed/bin/mcp-simple-pubmed"),
                         reason="MCP server not installed on this host")


@MCP
async def test_mcp_tool_runs_through_the_platform(client, analyst, worker):
    r = await client.post("/api/v1/tasks", json={
        "project_id": analyst["project_id"], "tool_id": "andybrandt.mcp-simple-pubmed",
        "inputs": {"query": "CRISPR delivery", "max_results": 2}}, headers=analyst["headers"])
    assert r.status_code == 201, r.text
    assert await run_once(worker) == ["succeeded"]
    d = (await client.get(f"/api/v1/tasks/{r.json()['id']}", headers=analyst["headers"])).json()
    assert d["task"]["state"] == "succeeded"
    assert "pmid" in d["raw_results"][0]["stdout"]
    phases = [x["phase"] for x in d["task"]["result"]["lifecycle"]]
    assert phases == ["validate", "prepare", "execute", "collect", "cleanup"]


@pytest.mark.skipif(os.environ.get("UIP_LIVE_API") != "1",
                    reason="live external API: set UIP_LIVE_API=1 where egress to api.openalex.org is allowed")
async def test_http_api_tool_runs_through_the_platform(client, analyst, worker):
    """The HTTP API adapter against the live OpenAlex API (no key, allowlisted destination).

    Opt-in because CI runners sometimes block or throttle egress to public APIs; the recorded run for the report is
    `83bd695f` (local, `egress:allowlisted`), and the adapter's contract is covered without the network in
    tests/unit/test_http_api_adapter.py.
    """
    r = await client.post("/api/v1/tasks", json={
        "project_id": analyst["project_id"], "tool_id": "openalex.works",
        "inputs": {"search": "tool orchestration", "per_page": 2}}, headers=analyst["headers"])
    assert r.status_code == 201, r.text
    assert await run_once(worker) == ["succeeded"]
    d = (await client.get(f"/api/v1/tasks/{r.json()['id']}", headers=analyst["headers"])).json()
    assert d["task"]["state"] == "succeeded", d["task"]
    assert d["raw_results"][0]["network_isolation"] == "egress:allowlisted"
    assert "\"meta\"" in d["raw_results"][0]["stdout"]
