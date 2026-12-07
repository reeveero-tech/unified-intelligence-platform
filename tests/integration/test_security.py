"""Security: config validation, AES-GCM secrets with audit, log redaction."""
import base64
import logging

import pytest
from pydantic import ValidationError

from app.core.config_manager import load_settings
from app.monitoring.application_logging import RedactingFilter, redact, register_secret
from app.security import secrets_manager


def test_settings_reject_bad_values():
    good = dict(database_url="postgresql+asyncpg://u:s3cr3tpw@h/db", redis_url="redis://h:6379/0",
                master_key=base64.urlsafe_b64encode(b"k" * 32).decode())
    load_settings(**good)
    with pytest.raises(ValidationError):
        load_settings(**{**good, "master_key": base64.urlsafe_b64encode(b"short").decode()})
    with pytest.raises(ValidationError):
        load_settings(**{**good, "database_url": "postgresql+asyncpg://uip:change-me@h/db"})


async def test_secret_roundtrip_and_audit(app, settings):
    async with app.state.sessionmaker() as s:
        await secrets_manager.put_secret(s, settings.master_key_bytes, "it.api_key", "sk-very-secret-value", actor="test")
        await s.commit()
        raw = (await s.execute(__import__("sqlalchemy").text("select ciphertext from secrets where name='it.api_key'"))).scalar()
        assert b"sk-very-secret-value" not in raw
        out = await secrets_manager.resolve(s, settings.master_key_bytes, ["it.api_key"], actor="test", task_id="t")
        assert out == {"it.api_key": "sk-very-secret-value"}
        with pytest.raises(secrets_manager.SecretNotFound):
            await secrets_manager.resolve(s, settings.master_key_bytes, ["missing"], actor="test", task_id="t")
    assert redact("leak sk-very-secret-value") == "leak ***"


def test_log_redaction():
    register_secret("hunter2-super-secret")
    rec = logging.LogRecord("x", logging.INFO, "", 0, "pw=%s auth=Bearer abc.def url=postgresql://u:pw123@h/db",
                            ("hunter2-super-secret",), None)
    RedactingFilter().filter(rec)
    assert "hunter2" not in rec.msg and "abc.def" not in rec.msg and "pw123" not in rec.msg
