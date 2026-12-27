import pytest
from fastapi.testclient import TestClient

from backend import seed
from backend.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Return a client for the backend with a fresh queue."""
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "test.db"))
    seed.reset()
    return TestClient(app)
