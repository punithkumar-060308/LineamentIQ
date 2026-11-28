"""Pytest fixtures for isolated SQLite test DB and FastAPI TestClient."""

from __future__ import annotations

import os
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def test_workspace(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("lineamentiq_test_data")
    os.environ["LINEAMENTIQ_DATA_DIR"] = str(root)
    os.environ["LINEAMENTIQ_DB_PATH"] = str(root / "test.db")
    return root
