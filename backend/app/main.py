"""
Entry point: `uvicorn app.main:app`. Builds the app from validated settings (fails fast on bad config).
Status: IMPLEMENTED (phase 1). Tests: tests/integration/test_api.py
"""
from app.core.application import create_app

app = create_app()
