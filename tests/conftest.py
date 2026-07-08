import os
import tempfile
import pytest
from sqlalchemy import text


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


@pytest.fixture()
def clean_db(engine):
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE bookings, ticket_tiers, events, users "
                          "RESTART IDENTITY CASCADE"))
    return engine


@pytest.fixture()
def seed_one_seat(clean_db):
    """One event, one tier with exactly ONE seat, two users."""
    eng = clean_db
    with eng.begin() as conn:
        conn.execute(text("INSERT INTO users(email) VALUES('a@x.com'),('b@x.com')"))
        conn.execute(text("INSERT INTO events(name,venue,starts_at) "
                          "VALUES('Show','Hall',now())"))
        conn.execute(text("""
            INSERT INTO ticket_tiers(event_id,name,price_cents,total_quantity)
            VALUES(1,'GA',5000,1)
        """))
    return eng  # tier_id is always 1


def confirmed_count(engine, tier_id):
    from sqlalchemy import text
    with engine.connect() as conn:
        return conn.execute(text(
            "SELECT COALESCE(SUM(quantity),0) FROM bookings "
            "WHERE ticket_tier_id=:t AND status='confirmed'"),
            {"t": tier_id}).scalar_one()
