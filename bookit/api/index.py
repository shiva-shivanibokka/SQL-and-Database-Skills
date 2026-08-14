import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import NoResultFound
from bookit.db import get_engine
from bookit.booking import book_naive, book_safe, available
from bookit.errors import SoldOut

app = FastAPI(title="BookIt", description="Ticketing API — concurrency demo")

# ponytail: lazy engine — module-level get_engine() would run at import time,
# before tests/conftest.py sets DATABASE_URL. Deferred to first request instead.
_engine = None


def _db():
    global _engine
    if _engine is None:
        _engine = get_engine()
    return _engine


class BookReq(BaseModel):
    tier_id: int
    user_id: int
    qty: int = 1


@app.get("/api/availability/{tier_id}")
def get_availability(tier_id: int):
    try:
        with _db().connect() as conn:
            return {"tier_id": tier_id, "available": available(conn, tier_id)}
    except NoResultFound:
        raise HTTPException(status_code=404, detail="ticket tier not found")


def _book(fn, req: BookReq):
    try:
        return {"booking_id": fn(_db(), req.tier_id, req.user_id, req.qty)}
    except SoldOut:
        raise HTTPException(status_code=409, detail="sold out")
    except NoResultFound:
        raise HTTPException(status_code=404, detail="ticket tier not found")


@app.post("/api/book")
def post_book(req: BookReq):
    return _book(book_naive, req)


@app.post("/api/book-safe")
def post_book_safe(req: BookReq):
    return _book(book_safe, req)


@app.post("/api/reset-demo")
def reset_demo():
    """Reset to a single 1-seat tier so the visualizer race is repeatable.

    Gated behind DEMO_MODE because it TRUNCATEs every table with no auth. That
    is fine for a throwaway demo database whose entire contents this endpoint
    recreates, and catastrophic anywhere else — so the deployment has to opt in
    explicitly rather than inherit the behaviour by accident.
    """
    if os.getenv("DEMO_MODE") != "1":
        raise HTTPException(
            status_code=403,
            detail="Disabled. This endpoint truncates every table; set DEMO_MODE=1 "
                   "to enable it, and only against a database you can afford to lose.",
        )
    with _db().begin() as conn:
        conn.execute(text("TRUNCATE bookings, ticket_tiers, events, users "
                          "RESTART IDENTITY CASCADE"))
        conn.execute(text("INSERT INTO users(email) VALUES('a@x.com'),('b@x.com')"))
        conn.execute(text("INSERT INTO events(name,venue,starts_at) "
                          "VALUES('Demo Show','Demo Hall',now())"))
        conn.execute(text("INSERT INTO ticket_tiers(event_id,name,price_cents,total_quantity) "
                          "VALUES(1,'GA',5000,1)"))
    return {"tier_id": 1}
