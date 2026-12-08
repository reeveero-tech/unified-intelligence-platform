"""Service adapter: starts a REAL local HTTP server process, probes it, calls it and stops it."""
import socket
import sys
import time

import pytest

from app.contracts.tasks import TaskEnvelope
from app.integrations.service_adapter import ServiceAdapter


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def manifest(start, port):
    return {
        "id": "test.service", "inputs": [],
        "network": {"requires_internet": False},
        "resources": {"memory_mb": 128, "cpu_seconds": 20},
        "adapter": {"type": "service", "start": start, "port": port,
                    "health": {"path": "/", "expect_status": 200, "timeout_seconds": 15},
                    "request": {"method": "GET", "path": "/", "timeout_seconds": 5},
                    "stop_timeout_seconds": 3},
    }


def task() -> TaskEnvelope:
    return TaskEnvelope(task_id="t1", project_id="p1", created_by="u1", tool_id="test.service", tool_version="1", inputs={}, attempt=1,
                        timeout_seconds=30)


async def test_service_is_started_probed_called_and_stopped(tmp_path):
    port = free_port()
    start = [sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1", "--directory", str(tmp_path)]
    (tmp_path / "hello.txt").write_text("hi")
    async def never_cancel():
        return False
    outcome, result = await ServiceAdapter().execute(task(), manifest(start, port), tmp_path, never_cancel)
    assert result.status == "succeeded", result.error
    assert "hello.txt" in result.artifacts[0].value
    # the port is free again: the process was stopped by cleanup
    time.sleep(0.3)
    s = socket.socket()
    assert s.connect_ex(("127.0.0.1", port)) != 0
    s.close()


async def test_unhealthy_service_fails_with_a_specific_code(tmp_path):
    port = free_port()
    start = [sys.executable, "-c", "import time; time.sleep(30)"]
    async def never_cancel():
        return False
    _, result = await ServiceAdapter().execute(task(), manifest(start, port), tmp_path, never_cancel)
    assert result.status == "failed" and result.error.code == "service_unhealthy"
