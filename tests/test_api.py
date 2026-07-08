from fastapi.testclient import TestClient
from bookit.api.index import app

client = TestClient(app)


def test_safe_endpoint_prevents_oversell(seed_one_seat):
    # fire two safe bookings at a 1-seat tier
    r1 = client.post("/api/book-safe", json={"tier_id": 1, "user_id": 1, "qty": 1})
    r2 = client.post("/api/book-safe", json={"tier_id": 1, "user_id": 2, "qty": 1})
    codes = sorted([r1.status_code, r2.status_code])
    assert codes == [200, 409]  # one booked, one sold out


def test_availability_404_for_missing_tier(seed_one_seat):
    r = client.get("/api/availability/999")
    assert r.status_code == 404


def test_openapi_schema_renders():
    r = client.get("/openapi.json")
    assert r.status_code == 200


def test_reset_demo_seeds_one_seat_tier(engine):
    r = client.post("/api/reset-demo")
    assert r.status_code == 200
    assert r.json() == {"tier_id": 1}
    av = client.get("/api/availability/1")
    assert av.json()["available"] == 1
