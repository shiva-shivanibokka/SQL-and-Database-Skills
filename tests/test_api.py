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


def test_reset_demo_seeds_one_seat_tier(engine, monkeypatch):
    # The endpoint TRUNCATEs every table, so it is gated behind DEMO_MODE.
    monkeypatch.setenv("DEMO_MODE", "1")
    r = client.post("/api/reset-demo")
    assert r.status_code == 200
    assert r.json() == {"tier_id": 1}
    av = client.get("/api/availability/1")
    assert av.json()["available"] == 1


def test_reset_demo_refused_without_demo_mode(engine, monkeypatch):
    """The gate is the point: unset means refused, not merely discouraged.

    Without this, nothing stops the flag being dropped from a deployment and
    an unauthenticated TRUNCATE of every table going live unnoticed.
    """
    monkeypatch.delenv("DEMO_MODE", raising=False)
    r = client.post("/api/reset-demo")
    assert r.status_code == 403
    assert "DEMO_MODE" in r.json()["detail"]
