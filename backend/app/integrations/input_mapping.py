"""
Component: InputMapping (integrations/input_mapping)
Status: IMPLEMENTED (phase 1).
Validates task inputs against manifest `inputs` (type, required, enum, max_length, unknown keys rejected) and turns
adapter.args templates into an argument vector. Values are always separate argv items - never concatenated into a
shell string - so user input cannot become a command.
Tests: tests/integration/test_contracts.py
"""
from __future__ import annotations

TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "file": dict}


class InputError(ValueError):
    pass


def validate_inputs(spec: list[dict], inputs: dict) -> dict:
    known = {s["name"]: s for s in spec}
    unknown = set(inputs) - set(known)
    if unknown:
        raise InputError(f"unknown inputs: {sorted(unknown)}")
    for name, s in known.items():
        if name not in inputs or inputs[name] is None:
            if s.get("required"):
                raise InputError(f"missing required input: {name}")
            continue
        v = inputs[name]
        t = TYPES[s["type"]]
        if s["type"] == "file":
            if not isinstance(v, dict) or not v.get("filename") or not (
                    v.get("content_base64") is not None or v.get("content") is not None):
                raise InputError(f"input {name} must be {{'filename', 'content_base64'|'content'}}")
            continue
        if isinstance(v, bool) and s["type"] != "boolean" or not isinstance(v, t):
            raise InputError(f"input {name} must be {s['type']}")
        if "enum" in s and v not in s["enum"]:
            raise InputError(f"input {name} must be one of {s['enum']}")
        if isinstance(v, str) and len(v) > s.get("max_length", 10_000):
            raise InputError(f"input {name} too long")
        if isinstance(v, str) and "\x00" in v:
            raise InputError(f"input {name} contains NUL")
    return {k: v for k, v in inputs.items() if v is not None}


def build_argv(arg_templates: list, inputs: dict) -> list[str]:
    argv: list[str] = []
    for t in arg_templates:
        if isinstance(t, str):
            argv.append(t)
            continue
        if t["input"] not in inputs:
            continue
        v = inputs[t["input"]]
        if t.get("kind") == "bool_flag":       # presence-only switch: `-s` is appended only when true
            if v:
                argv.append(t["flag"])
            continue
        v = ("true" if v else "false") if isinstance(v, bool) else str(v)
        if "flag" in t:
            argv.append(t["flag"])
        argv.append(v)
    return argv
