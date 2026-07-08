from sqlalchemy import text


def test_can_connect(engine):
    with engine.connect() as conn:
        assert conn.execute(text("SELECT 1")).scalar_one() == 1
