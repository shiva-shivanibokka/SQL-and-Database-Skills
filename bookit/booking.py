import time
from sqlalchemy import text, Engine
from bookit.errors import SoldOut

_AVAILABLE_SQL = text("""
    SELECT t.total_quantity - COALESCE(SUM(b.quantity), 0)
    FROM ticket_tiers t
    LEFT JOIN bookings b
      ON b.ticket_tier_id = t.id AND b.status = 'confirmed'
    WHERE t.id = :tier_id
    GROUP BY t.total_quantity
""")

_INSERT_SQL = text("""
    INSERT INTO bookings(user_id, ticket_tier_id, quantity, status)
    VALUES(:user_id, :tier_id, :qty, 'confirmed')
    RETURNING id
""")

_LOCK_TIER_SQL = text("SELECT id FROM ticket_tiers WHERE id = :tier_id FOR UPDATE")


def available(conn, tier_id: int) -> int:
    return conn.execute(_AVAILABLE_SQL, {"tier_id": tier_id}).scalar_one()


def book_naive(engine: Engine, tier_id: int, user_id: int,
               qty: int = 1, race_delay: float = 0.0) -> int:
    """BUGGY on purpose: read-check-write with no lock. Two concurrent callers
    both read the same availability and both insert -> oversell."""
    with engine.begin() as conn:
        if available(conn, tier_id) < qty:
            raise SoldOut()
        if race_delay:
            time.sleep(race_delay)  # ponytail: widens the read->write window so the race is deterministic in tests
        return conn.execute(_INSERT_SQL,
                            {"user_id": user_id, "tier_id": tier_id, "qty": qty}).scalar_one()


def book_safe(engine: Engine, tier_id: int, user_id: int,
              qty: int = 1, race_delay: float = 0.0) -> int:
    """Concurrency-correct: lock the tier row FOR UPDATE so concurrent bookers
    serialize. The second caller blocks until the first commits, then re-reads
    availability and correctly sees the seat is gone."""
    with engine.begin() as conn:
        conn.execute(_LOCK_TIER_SQL, {"tier_id": tier_id})  # row lock held until commit
        if available(conn, tier_id) < qty:
            raise SoldOut()
        if race_delay:
            time.sleep(race_delay)
        return conn.execute(_INSERT_SQL,
                            {"user_id": user_id, "tier_id": tier_id, "qty": qty}).scalar_one()
