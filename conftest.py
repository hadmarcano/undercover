import pytest

from backend import db


@pytest.fixture(autouse=True)
def database(tmp_path, monkeypatch):
    """Give every test a fresh database seeded from data/."""
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    db.reset()
