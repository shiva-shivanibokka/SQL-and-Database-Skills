from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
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
