"""Project / API-key management endpoints must be protected by ADMIN_API_TOKEN."""

import pytest

from app.core.config import Settings, get_settings, validate_production_settings

TOKEN = "t" * 32


@pytest.fixture()
def admin_env(monkeypatch):
    def _set(app_env: str, token: str | None):
        monkeypatch.setenv("APP_ENV", app_env)
        if token is None:
            monkeypatch.delenv("ADMIN_API_TOKEN", raising=False)
        else:
            monkeypatch.setenv("ADMIN_API_TOKEN", token)
        get_settings.cache_clear()

    yield _set
    get_settings.cache_clear()


def test_dev_without_token_is_open(client, admin_env):
    admin_env("development", None)
    assert client.post("/api/v1/projects", json={"name": "p"}).status_code == 201


def test_production_without_token_is_disabled(client, admin_env):
    admin_env("production", None)
    assert client.post("/api/v1/projects", json={"name": "p"}).status_code == 503
    assert client.get("/api/v1/projects").status_code == 503


def test_token_required_and_checked(client, admin_env):
    admin_env("production", TOKEN)
    assert client.post("/api/v1/projects", json={"name": "p"}).status_code == 401
    bad = client.post("/api/v1/projects", json={"name": "p"}, headers={"X-Admin-Token": "wrong"})
    assert bad.status_code == 401
    ok = client.post("/api/v1/projects", json={"name": "p"}, headers={"X-Admin-Token": TOKEN})
    assert ok.status_code == 201


def test_api_key_endpoints_protected(client, admin_env):
    admin_env("production", TOKEN)
    h = {"X-Admin-Token": TOKEN}
    pid = client.post("/api/v1/projects", json={"name": "p"}, headers=h).json()["id"]
    assert client.post(f"/api/v1/projects/{pid}/api-keys", json={"name": "k"}).status_code == 401
    created = client.post(f"/api/v1/projects/{pid}/api-keys", json={"name": "k"}, headers=h)
    assert created.status_code == 201
    kid = created.json()["id"]
    assert client.get(f"/api/v1/projects/{pid}/api-keys").status_code == 401
    assert client.delete(f"/api/v1/projects/{pid}/api-keys/{kid}").status_code == 401
    assert client.delete(f"/api/v1/projects/{pid}/api-keys/{kid}", headers=h).status_code == 204


def test_production_settings_validation():
    good = Settings(
        APP_ENV="production",
        ADMIN_API_TOKEN=TOKEN,
        DATABASE_URL="postgresql+psycopg://u:S3cretpw@postgres:5432/db",
        CORS_ORIGINS=["https://dash.example.com"],
        ALLOW_DEV_AUTH_FALLBACK=False,
        _env_file=None,
    )
    assert validate_production_settings(good) == []

    bad = Settings(APP_ENV="production", CORS_ORIGINS=["*"], ALLOW_DEV_AUTH_FALLBACK=True, _env_file=None)
    problems = validate_production_settings(bad)
    assert len(problems) == 4

    dev = Settings(APP_ENV="development", _env_file=None)
    assert validate_production_settings(dev) == []
