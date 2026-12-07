"""Contracts: ToolManifest validation, TaskEnvelope, state machine, input/output mapping, event catalog."""
import copy
import json
from pathlib import Path

import pytest

from app.contracts.adapter import ProcessOutcome
from app.contracts.events import EVENT_TYPES, DomainEvent
from app.contracts.manifest import ManifestError, ToolManifest
from app.contracts.tasks import ALLOWED_TRANSITIONS, TERMINAL_STATES, TaskEnvelope, TaskState, can_transition
from app.integrations.cli_adapter import CliAdapter
from app.integrations.input_mapping import InputError, build_argv, validate_inputs
from app.integrations.output_mapping import OutputError, map_output

ECHO = json.loads((Path(__file__).resolve().parents[2] / "manifests/tools/uip.demo.echo.json").read_text())


def test_echo_manifest_valid():
    m = ToolManifest.from_dict(ECHO)
    assert m.id == "uip.demo.echo" and m.trust == "builtin" and len(m.sha256) == 64


@pytest.mark.parametrize("mutate,msg", [
    (lambda d: d.pop("license"), "license"),
    (lambda d: d.pop("adapter"), "adapter"),
    (lambda d: d.update(id="Bad ID"), "id"),
    (lambda d: d["run"].update(runtime="cobol"), "runtime"),
])
def test_manifest_rejections(mutate, msg):
    d = copy.deepcopy(ECHO)
    mutate(d)
    with pytest.raises(ManifestError, match=msg):
        ToolManifest.from_dict(d)


def test_envelope_roundtrip_and_version_guard():
    e = TaskEnvelope(task_id="t", tool_id="x", tool_version="1", inputs={"a": 1}, attempt=1, timeout_seconds=5,
                     project_id="p", created_by="u")
    assert TaskEnvelope.from_dict(e.to_dict()) == e
    with pytest.raises(ValueError):
        TaskEnvelope.from_dict({**e.to_dict(), "schema_version": 1})


def test_state_machine_terminal_states_are_final():
    for s in TERMINAL_STATES:
        assert ALLOWED_TRANSITIONS[s] == set()
    assert can_transition("running", "retrying") and can_transition("retrying", "queued")
    assert not can_transition("failed", "queued") and not can_transition("pending", "running")
    assert {s for s in TaskState} == set(ALLOWED_TRANSITIONS)


def test_input_validation():
    spec = ECHO["inputs"]
    assert validate_inputs(spec, {"message": "hi"}) == {"message": "hi"}
    for bad in ({}, {"message": 1}, {"message": "x", "mode": "rm"}, {"message": "x", "evil": "1"}, {"message": "a" * 2001}):
        with pytest.raises(InputError):
            validate_inputs(spec, bad)


def test_argv_never_shell():
    argv = build_argv(ECHO["adapter"]["args"], {"message": "; rm -rf / $(id)", "mode": "ok"})
    assert argv == ["--message", "; rm -rf / $(id)", "--mode", "ok"]


def test_output_mapping_and_unknown_entity_type():
    arts = map_output(ECHO["adapter"]["output"], json.dumps({"echo": "a", "entities": [{"type": "email", "value": "a@b.c"}]}))
    assert [a.type for a in arts] == ["json", "text", "entity.email"]
    with pytest.raises(OutputError):
        map_output(ECHO["adapter"]["output"], json.dumps({"entities": [{"type": "spaceship", "value": "x"}]}))


def test_adapter_classifies_errors():
    t = TaskEnvelope(task_id="t", tool_id="uip.demo.echo", tool_version="1", inputs={}, attempt=1, timeout_seconds=1,
                     project_id="p", created_by="u")
    a = CliAdapter()
    assert a.parse_output(t, ECHO, ProcessOutcome(3, "", "boom", 1)).error.code == "tool_exit_nonzero"
    assert a.parse_output(t, ECHO, ProcessOutcome(None, "", "", 1, timed_out=True)).error.retryable
    assert a.parse_output(t, ECHO, ProcessOutcome(0, "not json", "", 1)).error.code == "output_invalid"


def test_event_catalog():
    assert len(EVENT_TYPES) == len(set(EVENT_TYPES))
    with pytest.raises(ValueError):
        DomainEvent("nope", "now", None, {})
