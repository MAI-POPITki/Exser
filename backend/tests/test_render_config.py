import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app


@pytest.fixture
def production(monkeypatch):
    monkeypatch.setenv("PRODUCTION", "true")
    monkeypatch.setenv("SECRET_KEY", "a" * 40)
    monkeypatch.setenv("CORS_ORIGINS", "https://exser-frontend.onrender.com")
    monkeypatch.setenv("CORS_ORIGIN_REGEX", r"^https://.*\.onrender\.com$")
    get_settings.cache_clear()
    try:
        yield
    finally:
        get_settings.cache_clear()


def test_render_only_allows_explicit_origins(production):
    with TestClient(create_app()) as client:
        for host, status in [("exser-frontend", 200), ("unrelated", 400)]:
            origin = f"https://{host}.onrender.com"
            response = client.options(
                "/api/v1/ai/help",
                headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
            )
            assert response.status_code == status
            assert response.headers.get("access-control-allow-origin") == (
                origin if status == 200 else None
            )


@pytest.mark.parametrize(
    ("key", "value"),
    [("SECRET_KEY", "short"), ("SECRET_KEY", "change-me" * 5), ("CORS_ORIGINS", "*")],
)
def test_invalid_production_config(production, monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError, match=key):
        get_settings()
