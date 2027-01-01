from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.db import get_db
from app.main import create_app


class _DummySession:
    def execute(self, *_args, **_kwargs):
        return None

    def commit(self):
        return None

    def close(self):
        return None


def make_test_client() -> TestClient:
    app = create_app()

    def _override_db():
        yield _DummySession()

    app.dependency_overrides[get_db] = _override_db
    return TestClient(app)


@pytest.fixture
def client(monkeypatch) -> Generator[TestClient, None, None]:
    monkeypatch.setenv("ENV", "local")
    monkeypatch.setenv("AUTH_MODE", "local_dev")
    monkeypatch.setenv("LOCAL_DEV_JWT_SECRET", "test-secret-key-at-least-32-bytes-long")
    get_settings.cache_clear()
    with make_test_client() as test_client:
        yield test_client
    get_settings.cache_clear()
