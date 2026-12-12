"""Isolate tests from local API keys and tunable rule thresholds."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from utils.config import Settings, get_settings


@pytest.fixture(autouse=True)
def reset_settings(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    for name, field in Settings.model_fields.items():
        if not name.startswith("openai_"):
            monkeypatch.setenv(name.upper(), str(field.default))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def mock_http(monkeypatch):
    def install(handler):
        async def send(self, request, **kwargs):
            response = handler(request)
            response.request = request
            return response

        monkeypatch.setattr(httpx.AsyncClient, "send", send)

    return install
