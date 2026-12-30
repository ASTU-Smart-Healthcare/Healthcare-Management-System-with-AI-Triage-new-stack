from types import SimpleNamespace

from app.core import security
from app.core.config import get_settings
from tests.conftest import make_test_client


def test_healthcheck(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_local_dev_token_and_openapi(client):
    token_resp = client.post(
        "/api/v1/dev/token",
        json={"user_id": "test-user", "roles": ["nurse"], "permissions": ["system:read"]},
    )
    assert token_resp.status_code == 200
    token = token_resp.json()["access_token"]

    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["user_id"] == "test-user"

    openapi_resp = client.get("/openapi.json")
    assert openapi_resp.status_code == 200
    assert openapi_resp.json()["info"]["title"]


def test_dev_token_unavailable_outside_local(monkeypatch):
    for env_name in ("production", "staging"):
        monkeypatch.setenv("ENV", env_name)
        monkeypatch.setenv("AUTH_MODE", "local_dev")
        get_settings.cache_clear()
        with make_test_client() as non_local_client:
            resp = non_local_client.post(
                "/api/v1/dev/token",
                json={"user_id": "test-user", "roles": ["nurse"], "permissions": ["*"]},
            )
            assert resp.status_code == 404
    get_settings.cache_clear()


def test_hs256_dev_token_rejected_outside_local(monkeypatch):
    # Mint a valid HS256 dev token under ENV=local
    monkeypatch.setenv("ENV", "local")
    monkeypatch.setenv("AUTH_MODE", "local_dev")
    monkeypatch.setenv("LOCAL_DEV_JWT_SECRET", "test-secret-key-at-least-32-bytes-long")
    get_settings.cache_clear()
    dev_token = security.create_local_dev_token("test-user", ["administrator"], ["*"])

    # Switch to ENV=production with JWKS verification (mocked signing key)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("AUTH_MODE", "local_dev")
    monkeypatch.setenv("SUPABASE_JWKS_URL", "https://example.supabase.co/auth/v1/.well-known/jwks.json")
    monkeypatch.setenv("SUPABASE_JWT_ISSUER", "https://example.supabase.co/auth/v1")
    get_settings.cache_clear()

    class _FakeJWKClient:
        def __init__(self, *_args, **_kwargs):
            pass

        def get_signing_key_from_jwt(self, _token):
            return SimpleNamespace(key="not-an-rsa-key-or-ignored")

    monkeypatch.setattr(security, "PyJWKClient", _FakeJWKClient)

    with make_test_client() as prod_client:
        resp = prod_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {dev_token}"},
        )
        assert resp.status_code == 401
    get_settings.cache_clear()
