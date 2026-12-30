"""
Shared pytest fixtures ensuring every test uses an isolated temporary SQLite
database and never touches the actual development database (`data/playforge.db`).
"""

from collections.abc import Generator
from pathlib import Path

import pytest
from sqlalchemy.orm import sessionmaker

from backend.api import app
from backend.db.database import create_db_engine, get_db, init_db


@pytest.fixture(autouse=True)
def isolated_test_db(tmp_path: Path) -> Generator[sessionmaker, None, None]:
    db_file = tmp_path / "test_playforge.db"
    test_engine = create_db_engine(f"sqlite:///{db_file}")
    init_db(test_engine)
    testing_session_local = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    def _override_get_db():
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    yield testing_session_local
    app.dependency_overrides.pop(get_db, None)
    test_engine.dispose()
