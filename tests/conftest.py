import os

import pytest

from app.config import Settings
from app.db import Base, make_db


@pytest.fixture
def config(tmp_path):
    return Settings(
        _env_file=None,
        database_url=os.getenv("TEST_DATABASE_URL", f"sqlite:///{tmp_path}/research.db"),
        checkpoint_path=str(tmp_path / "checkpoints.db"),
        research_mode="corpus",
        requests_per_minute=10000,
    )


@pytest.fixture
def sessions(config):
    engine, factory = make_db(config.database_url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield factory
    Base.metadata.drop_all(engine)
    engine.dispose()
