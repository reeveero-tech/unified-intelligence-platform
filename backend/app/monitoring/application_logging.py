"""
Component: ApplicationLogging (monitoring/application_logging)
Status: IMPLEMENTED (phase 1).
JSON-ish structured logging via stdlib logging with a RedactingFilter that masks known secret values
(master key, DB/Redis URLs passwords, session tokens registered at runtime) and bearer tokens.
Tests: tests/integration/test_security.py::test_log_redaction
"""
from __future__ import annotations

import json
import logging
import re

_SECRETS: set[str] = set()
_BEARER = re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+")
_URL_PW = re.compile(r"(://[^:/@\s]+:)[^@\s]+@")


def register_secret(value: str) -> None:
    if value and len(value) >= 6:
        _SECRETS.add(value)


def redact(text: str) -> str:
    for s in _SECRETS:
        text = text.replace(s, "***")
    text = _BEARER.sub(r"\1***", text)
    return _URL_PW.sub(r"\1***@", text)


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = ()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps({"ts": self.formatTime(record), "level": record.levelname, "logger": record.name,
                           "msg": record.getMessage()})


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    root.setLevel(level)
    if not any(isinstance(f, RedactingFilter) for h in root.handlers for f in h.filters):
        h = logging.StreamHandler()
        h.setFormatter(JsonFormatter())
        h.addFilter(RedactingFilter())
        root.handlers = [h]
