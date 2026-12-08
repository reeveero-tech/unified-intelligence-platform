"""HTTP API adapter: egress allowlist, input templating, response mapping - no network in these tests."""
import pytest

from app.contracts.tasks import TaskEnvelope
from app.integrations.base_adapter import AdapterError
from app.integrations.http_api_adapter import HttpApiAdapter, _host_allowed

MANIFEST = {
    "id": "openalex.works", "inputs": [{"name": "search", "type": "string", "required": True}],
    "network": {"declared_destinations": ["api.openalex.org"], "requires_internet": True},
    "adapter": {"type": "http_api",
                "request": {"method": "GET", "url": "https://api.openalex.org/works",
                            "query": {"search": {"input": "search"}}},
                "response": {"parser": "json", "artifacts": [{"path": "meta.count", "type": "text"}]}},
}


def task(**inputs) -> TaskEnvelope:
    return TaskEnvelope(task_id="t1", project_id="p1", created_by="u1", tool_id="openalex.works", tool_version="v1", inputs=inputs, attempt=1,
                        timeout_seconds=30)


def test_allowlist_matches_host_only():
    assert _host_allowed("https://api.openalex.org/works", ["api.openalex.org"])
    assert not _host_allowed("https://evil.example.com/x", ["api.openalex.org"])
    assert not _host_allowed("https://api.openalex.org.evil.com/x", ["api.openalex.org"])


def test_validate_refuses_a_host_that_is_not_declared():
    m = {**MANIFEST, "adapter": {**MANIFEST["adapter"],
                                 "request": {**MANIFEST["adapter"]["request"], "url": "https://example.com/x"}}}
    with pytest.raises(AdapterError) as e:
        HttpApiAdapter().validate(task(search="x"), m)
    assert e.value.code == "network_blocked"


def test_validate_refuses_plain_http():
    m = {**MANIFEST, "adapter": {**MANIFEST["adapter"],
                                 "request": {**MANIFEST["adapter"]["request"], "url": "http://api.openalex.org/works"}}}
    with pytest.raises(AdapterError):
        HttpApiAdapter().validate(task(search="x"), m)


def test_validate_refuses_an_unknown_input_in_the_query_template():
    with pytest.raises(AdapterError) as e:
        HttpApiAdapter().validate(task(), MANIFEST)   # `search` is required
    assert e.value.code == "input_invalid"


def test_select_maps_declared_paths():
    from app.integrations.http_api_adapter import _select
    arts = _select('{"meta": {"count": 42}, "results": []}', [{"path": "meta.count", "type": "text"}])
    assert {"type": "json", "value": {"meta": {"count": 42}, "results": []}, "file_ref": None} in [a.__dict__ for a in arts]
    assert [a.value for a in arts if a.type == "text"] == [42]
