"""Isolated database and orchestration fixtures for NEXUS-AgentOps tests."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from backend.api.main import create_app
from backend.db import DatabaseStore, reset_store
from backend.orchestration.graph import NexusOrchestrationEngine, reset_orchestration_engine


@pytest.fixture()
def isolated_store(tmp_path: Path) -> Iterator[DatabaseStore]:
    db_file = tmp_path / "test_nexus.db"
    store = reset_store(f"sqlite:///{db_file.as_posix()}")
    reset_orchestration_engine(store=store)
    try:
        yield store
    finally:
        store.engine.dispose()


@pytest.fixture()
def engine(isolated_store: DatabaseStore) -> NexusOrchestrationEngine:
    return reset_orchestration_engine(store=isolated_store)


@pytest.fixture()
def api_client(isolated_store: DatabaseStore) -> Iterator[TestClient]:
    app = create_app()
    with TestClient(app) as client:
        yield client
