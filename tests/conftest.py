import os
import tempfile
import pytest


@pytest.fixture(scope="session")
def engine():
    # CI sets DATABASE_URL to its postgres service; locally we boot pgserver.
    if not os.environ.get("DATABASE_URL"):
        import pgserver
        data_dir = os.path.join(tempfile.gettempdir(), "bookit_pgdata")
        os.makedirs(data_dir, exist_ok=True)
        server = pgserver.get_server(data_dir)
        os.environ["DATABASE_URL"] = server.get_uri()

    # Always self-migrate to head (idempotent) so a bare `pytest` run works
    # against a fresh DB, whether pgserver just booted it or CI supplied it.
    from alembic.config import Config
    from alembic import command
    command.upgrade(Config("alembic.ini"), "head")

    from bookit.db import get_engine
    eng = get_engine()
    yield eng
    eng.dispose()
