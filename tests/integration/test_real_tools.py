"""Readiness test for imported tools: a REAL tool from the inventory, run through the platform, no mocks.

Skipped unless the tool is built on this host (runtime/builds/<tool>.json with a verified build and the declared
entrypoint present) - CI without the binaries still runs every other gate. Locally:
  UIP_RUNTIME_DIR=... python -m pytest tests/integration/test_real_tools.py
"""
import base64
import json
import os
from pathlib import Path

import pytest

from workers.tool_worker.main import run_once

RUNTIME = Path(os.environ.get("UIP_RUNTIME_DIR", Path(__file__).resolve().parents[2] / "runtime"))


def built(tool: str, entry: str) -> bool:
    ev = RUNTIME / "builds" / f"{tool}.json"
    return ev.exists() and not json.loads(ev.read_text()).get("error") and (RUNTIME / entry).exists()


YARA = pytest.mark.skipif(not built("virustotal.yara", "build/yara/bin/yara"), reason="yara not built on this host")


@YARA
async def test_yara_scans_a_file_through_the_platform(client, analyst, worker):
    rules = b'rule IT_MATCHER { strings: $a = "IT_MARKER_42" condition: $a }\n'
    target = b"x\nIT_MARKER_42\ny\n"
    r = await client.post("/api/v1/tasks", json={
        "project_id": analyst["project_id"], "tool_id": "virustotal.yara",
        "inputs": {"rules": {"filename": "it.yar", "content_base64": base64.b64encode(rules).decode()},
                   "target": {"filename": "it.bin", "content_base64": base64.b64encode(target).decode()}}},
        headers=analyst["headers"])
    assert r.status_code == 201, r.text
    assert await run_once(worker) == ["succeeded"]
    d = (await client.get(f"/api/v1/tasks/{r.json()['id']}", headers=analyst["headers"])).json()
    assert d["task"]["state"] == "succeeded"
    assert "IT_MATCHER" in d["raw_results"][0]["stdout"]
    assert d["raw_results"][0]["network_isolation"] == "netns"
