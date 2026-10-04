import os

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models.db_config import create_all, drop_all


@pytest.fixture()
def create_connecting():
    """
    Isolated SQLite DB for unit tests — no external MySQL required.
    Override with SQLITE_TEST_URL if needed.
    """
    db_url = os.getenv("SQLITE_TEST_URL", "sqlite:///:memory:")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Session = sessionmaker(bind=engine)
    session = Session()
    create_all(engine)
    yield session
    session.close()
    drop_all(engine)
    engine.dispose()
