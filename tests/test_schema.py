import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


def test_negative_quantity_rejected(engine):
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO events(name,venue,starts_at) "
                              "VALUES('e','v',now())"))
            conn.execute(text("""
                INSERT INTO ticket_tiers(event_id,name,price_cents,total_quantity)
                VALUES(1,'GA',1000,-5)
            """))


def test_status_check_rejects_bad_value(engine):
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO users(email) VALUES('a@x.com')"))
            conn.execute(text("INSERT INTO events(name,venue,starts_at) "
                              "VALUES('e','v',now())"))
            conn.execute(text("""
                INSERT INTO ticket_tiers(event_id,name,price_cents,total_quantity)
                VALUES(1,'GA',1000,10)
            """))
            conn.execute(text("""
                INSERT INTO bookings(user_id,ticket_tier_id,quantity,status)
                VALUES(1,1,1,'pending')
            """))
