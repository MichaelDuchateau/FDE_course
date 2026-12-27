import pytest
from fastapi.testclient import TestClient

from agent import __main__ as cli
from agent import main
from backend import seed
from backend.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Point the agent at a backend with a fresh queue, and return a client for it."""
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "test.db"))
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    monkeypatch.setattr(cli, "backend", lambda: TestClient(app))
    seed.reset()
    return TestClient(app)
