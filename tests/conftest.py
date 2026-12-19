"""Tests never touch the user's persistent database."""
import pytest


@pytest.fixture(autouse=True)
def isolated_database(tmp_path,monkeypatch):
    monkeypatch.setenv('SENTINEL_DATABASE_PATH',str(tmp_path/'test.sqlite3'))
