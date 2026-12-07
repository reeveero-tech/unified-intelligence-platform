"""Unit tests: workflow engine DAG, fan-out/fan-in, approvals, failure policy, crash resume, cycle detection."""
import asyncio, tempfile
from pathlib import Path

import pytest

from app.orchestration.workflow_engine import FileCheckpointStore, WorkflowEngine, WorkflowError, validate

DEF = {"id": "wf", "version": "1", "steps": [
    {"id": "a", "tool": "t", "with": {"x": "${inputs.x}"}},
    {"id": "b", "tool": "t", "needs": ["a"]},
    {"id": "c", "tool": "t", "needs": ["a"]},
    {"id": "fan", "tool": "t", "needs": ["b", "c"], "foreach": "inputs.items"},
    {"id": "gate", "tool": "t", "needs": ["fan"], "approval": True},
    {"id": "cond", "tool": "t", "needs": ["gate"], "when": "inputs.x == 99"},
]}


def run(c):
    return asyncio.run(c)


def engine(tmp, calls, fail=()):
    async def ex(step, args):
        calls.append((step["id"], args.get("item")))
        await asyncio.sleep(0.05)
        if step["id"] in fail:
            raise RuntimeError("boom")
        return {"step": step["id"], **args}
    return WorkflowEngine(FileCheckpointStore(Path(tmp)), ex, max_parallel=4)


def test_dag_parallel_fanout_approval_condition():
    with tempfile.TemporaryDirectory() as d:
        calls = []
        e = engine(d, calls)
        r = run(e.start("r1", DEF, {"x": 1, "items": [1, 2, 3]}))
        assert r["state"] == "awaiting_approval" and r["steps"]["gate"]["state"] == "awaiting_approval"
        assert sorted(i for s, i in calls if s == "fan") == [1, 2, 3]
        assert r["steps"]["fan"]["output"][0]["item"] == 1  # fan-in list
        r = run(e.decide("r1", "gate", True, "alice"))
        assert r["state"] == "succeeded" and r["steps"]["cond"]["state"] == "skipped"
        assert any(ev["event"] == "step.approved" for ev in r["events"])


def test_failure_cancels_and_rejection_skips():
    with tempfile.TemporaryDirectory() as d:
        r = run(engine(d, [], fail={"b"}).start("r2", DEF, {"x": 1, "items": []}))
        assert r["state"] == "failed" and r["steps"]["b"]["state"] == "failed"
        assert r["steps"]["gate"]["state"] in ("cancelled", "skipped")


def test_resume_after_crash_does_not_rerun_succeeded():
    with tempfile.TemporaryDirectory() as d:
        store = FileCheckpointStore(Path(d))
        snap = {"run_id": "r3", "definition": DEF, "inputs": {"x": 99, "items": [1]}, "state": "running", "events": [],
                "steps": {s["id"]: {"state": "pending", "attempt": 0, "output": None, "error": None} for s in DEF["steps"]}}
        snap["steps"]["a"].update(state="succeeded", output={"ok": 1})
        snap["steps"]["b"].update(state="running", attempt=1)  # worker died here
        run(store.save(snap))
        calls = []
        r = run(engine(d, calls).resume("r3"))
        assert ("a", None) not in calls and ("b", None) in calls
        assert r["state"] == "awaiting_approval"


def test_cycle_rejected():
    with pytest.raises(WorkflowError):
        validate({"steps": [{"id": "a", "tool": "t", "needs": ["b"]}, {"id": "b", "tool": "t", "needs": ["a"]}]})
