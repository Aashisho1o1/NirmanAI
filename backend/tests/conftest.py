import pytest

from backend import db


@pytest.fixture
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("NIRMANAI_DB", str(tmp_path / "test.db"))
    db.init()
    return db
