"""The adapter contract: four adapters registered, lifecycle defaults defined, unknown types refused."""
import pytest

from app.integrations.base_adapter import BaseAdapter, resolve_command
from app.integrations.integration_registry import ADAPTERS, get_adapter


def test_the_four_execution_shapes_are_registered():
    assert sorted(ADAPTERS) == ["cli", "http_api", "mcp", "service"]
    assert get_adapter("mcp").adapter_type == "mcp"
    with pytest.raises(LookupError):
        get_adapter("docker")


def test_owner_run_adapters_declare_it():
    assert get_adapter("http_api").owns_execution
    assert get_adapter("mcp").owns_execution
    assert get_adapter("service").owns_execution
    assert not get_adapter("cli").owns_execution
    assert BaseAdapter().owns_execution is False


def test_runtime_prefix_is_resolved(tmp_path):
    assert resolve_command(["RUNTIME:/envs/x/bin/tool", "--flag"], tmp_path) == [str(tmp_path / "envs/x/bin/tool"), "--flag"]
    assert resolve_command(["/usr/bin/env", "x"], tmp_path) == ["/usr/bin/env", "x"]
