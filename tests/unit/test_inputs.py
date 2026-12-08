"""File inputs land inside the task workdir only; outputs are collected without inputs."""
import base64

import pytest

from app.runtime.inputs import InputFileError, collect_outputs, materialize

SPEC = {"sample": {"name": "sample", "type": "file", "max_bytes": 1000},
        "msg": {"name": "msg", "type": "string"}}


def test_materialize_writes_the_file_inside_the_workdir(tmp_path):
    inputs = {"sample": {"filename": "a.bin", "content_base64": base64.b64encode(b"abc").decode()}, "msg": "hi"}
    clean, written = materialize(inputs, SPEC, tmp_path)
    assert written == [{"name": "sample", "filename": "a.bin", "path": str(tmp_path / "inputs" / "a.bin"), "bytes": 3}]
    assert (tmp_path / "inputs" / "a.bin").read_bytes() == b"abc"
    assert clean["sample"].endswith("inputs/a.bin") and clean["msg"] == "hi"


def test_traversal_is_rejected(tmp_path):
    with pytest.raises(InputFileError):
        materialize({"sample": {"filename": "../../etc/passwd", "content": "x"}}, SPEC, tmp_path)


def test_bad_base64_and_size_limit_are_rejected(tmp_path):
    with pytest.raises(InputFileError):
        materialize({"sample": {"filename": "a", "content_base64": "!!!"}}, SPEC, tmp_path)
    with pytest.raises(InputFileError):
        materialize({"sample": {"filename": "a", "content": "x" * 2000}}, SPEC, tmp_path)


def test_collect_outputs_skips_inputs_and_empty_files(tmp_path):
    (tmp_path / "inputs").mkdir()
    (tmp_path / "inputs" / "a.bin").write_bytes(b"in")
    (tmp_path / "out.txt").write_bytes(b"result")
    (tmp_path / "empty").write_bytes(b"")
    assert collect_outputs(tmp_path) == [("out.txt", b"result")]
