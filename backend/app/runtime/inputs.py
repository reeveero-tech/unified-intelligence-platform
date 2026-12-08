"""
Component: Task inputs on disk (runtime/inputs)
Status: IMPLEMENTED (phase 3): turns declared `file` inputs into real files inside the task workdir, and collects the
files a tool produced, so adapters keep building plain argument vectors.

Rules:
  - a file input is `{"filename": "<name>", "content_base64": "..."}` (or `content` for text)
  - the filename is basenamed, NUL/separator checked and length-limited; nothing escapes the workdir
  - files land in `<workdir>/inputs/<name>` and the adapter receives that absolute path instead of the object
  - a tool's own outputs are collected from `<workdir>/outputs/` (created if absent) and from files it wrote
    inside the workdir that were not inputs, capped by count and bytes
Tests: tests/unit/test_inputs.py
"""
from __future__ import annotations

import base64
import binascii
import os
from pathlib import Path

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_COLLECTED_FILES = 32
MAX_COLLECTED_BYTES = 8 * 1024 * 1024


class InputFileError(ValueError):
    pass


def _safe_name(name: str) -> str:
    raw = name.replace("\\", "/")
    if "/" in raw or ".." in raw or "\x00" in raw:
        raise InputFileError(f"invalid file name {name!r}: a bare file name is required")
    base = raw.strip()
    if not base or base in {".", ".."} or len(base) > 120:
        raise InputFileError(f"invalid file name {name!r}")
    return base


def materialize(inputs: dict, spec_by_name: dict[str, dict], workdir: Path) -> tuple[dict, list[dict]]:
    """Write declared file inputs under <workdir>/inputs and return the adapter-facing values."""
    out = dict(inputs)
    written: list[dict] = []
    for name, spec in spec_by_name.items():
        if spec.get("type") != "file" or name not in inputs:
            continue
        raw = inputs[name]
        if not isinstance(raw, dict) or "filename" not in raw:
            raise InputFileError(f"input {name} must be {{'filename','content_base64'}}")
        filename = _safe_name(str(raw["filename"]))
        if raw.get("content_base64") is not None:
            try:
                data = base64.b64decode(raw["content_base64"], validate=True)
            except (binascii.Error, ValueError) as e:
                raise InputFileError(f"input {name} is not valid base64") from e
        elif raw.get("content") is not None:
            data = str(raw["content"]).encode()
        else:
            raise InputFileError(f"input {name} has neither content_base64 nor content")
        limit = min(int(spec.get("max_bytes") or MAX_FILE_BYTES), MAX_FILE_BYTES)
        if len(data) > limit:
            raise InputFileError(f"input {name} exceeds {limit} bytes")
        d = workdir / "inputs"
        d.mkdir(parents=True, exist_ok=True)
        p = d / filename
        p.write_bytes(data)
        out[name] = str(p)
        written.append({"name": name, "filename": filename, "path": str(p), "bytes": len(data)})
    return out, written


def collect_outputs(workdir: Path) -> list[tuple[str, bytes]]:
    """Everything the tool wrote that is not an input, capped; the adapter contract never sees these paths."""
    collected: list[tuple[str, bytes]] = []
    total = 0
    for p in sorted(workdir.rglob("*")):
        if not p.is_file() or "inputs" in p.relative_to(workdir).parts:
            continue
        size = p.stat().st_size
        if size == 0 or size > MAX_COLLECTED_BYTES:
            continue
        if len(collected) >= MAX_COLLECTED_FILES or total + size > MAX_COLLECTED_BYTES:
            break
        collected.append((p.relative_to(workdir).as_posix(), p.read_bytes()))
        total += size
    return collected
