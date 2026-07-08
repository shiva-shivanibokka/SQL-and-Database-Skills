from sqlalchemy import text, Engine


def seed_bulk(engine: Engine, n_users=50_000, n_events=200,
              n_tiers=1_000, n_bookings=1_000_000):
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE bookings, ticket_tiers, events, users "
                          "RESTART IDENTITY CASCADE"))
        conn.execute(text("""
            INSERT INTO users(email)
            SELECT 'user' || g || '@example.com' FROM generate_series(1,:n) g
        """), {"n": n_users})
        conn.execute(text("""
            INSERT INTO events(name, venue, starts_at)
            SELECT 'Event ' || g, 'Venue ' || (g % 20),
                   now() + (g || ' days')::interval
            FROM generate_series(1,:n) g
        """), {"n": n_events})
        conn.execute(text("""
            INSERT INTO ticket_tiers(event_id, name, price_cents, total_quantity)
            SELECT (g % :ne) + 1, 'Tier ' || g, 2000 + (g % 50) * 100, 100000
            FROM generate_series(1,:n) g
        """), {"n": n_tiers, "ne": n_events})
        conn.execute(text("""
            INSERT INTO bookings(user_id, ticket_tier_id, quantity, status, created_at)
            SELECT (random()*:nu)::int + 1,
                   (random()*:nt)::int + 1,
                   1, 'confirmed',
                   now() - ((random()*365)::int || ' days')::interval
            FROM generate_series(1,:n) g
        """), {"n": n_bookings, "nu": n_users - 1, "nt": n_tiers - 1})


if __name__ == "__main__":
    from bookit.db import get_engine
    seed_bulk(get_engine())
    print("seeded")
