from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


def test_negative_quantity_rejected(engine):
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            eid = conn.execute(text(
                "INSERT INTO events(name,venue,starts_at) "
                "VALUES('e','v',now()) RETURNING id")).scalar_one()
            conn.execute(text(
                "INSERT INTO ticket_tiers(event_id,name,price_cents,total_quantity) "
                "VALUES(:e,'GA',1000,-5)"), {"e": eid})


def test_status_check_rejects_bad_value(engine):
    # Commit valid parent rows so the FK is satisfiable, then isolate the CHECK.
    with engine.begin() as conn:
        uid = conn.execute(text(
            "INSERT INTO users(email) VALUES(:em) RETURNING id"),
            {"em": f"chk-{uuid4()}@x.com"}).scalar_one()
        eid = conn.execute(text(
            "INSERT INTO events(name,venue,starts_at) "
            "VALUES('e','v',now()) RETURNING id")).scalar_one()
        tid = conn.execute(text(
            "INSERT INTO ticket_tiers(event_id,name,price_cents,total_quantity) "
            "VALUES(:e,'GA',1000,10) RETURNING id"), {"e": eid}).scalar_one()
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO bookings(user_id,ticket_tier_id,quantity,status) "
                "VALUES(:u,:t,1,'pending')"), {"u": uid, "t": tid})
