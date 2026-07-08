from alembic import op

revision = "V001"
down_revision = None


def upgrade():
    op.execute("""
    CREATE TABLE users (
        id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        email      TEXT NOT NULL UNIQUE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );

    CREATE TABLE events (
        id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        name      TEXT NOT NULL,
        venue     TEXT NOT NULL,
        starts_at TIMESTAMPTZ NOT NULL
    );

    CREATE TABLE ticket_tiers (
        id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        event_id       BIGINT NOT NULL REFERENCES events(id),
        name           TEXT NOT NULL,
        price_cents    INTEGER NOT NULL CHECK (price_cents >= 0),
        total_quantity INTEGER NOT NULL CHECK (total_quantity >= 0),
        UNIQUE (event_id, name)
    );

    CREATE TABLE bookings (
        id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        user_id        BIGINT NOT NULL REFERENCES users(id),
        ticket_tier_id BIGINT NOT NULL REFERENCES ticket_tiers(id),
        quantity       INTEGER NOT NULL CHECK (quantity > 0),
        status         TEXT NOT NULL DEFAULT 'confirmed'
                       CHECK (status IN ('confirmed','cancelled')),
        created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
    );

    CREATE INDEX idx_bookings_tier ON bookings(ticket_tier_id);
    """)


def downgrade():
    op.execute("""
    DROP TABLE bookings;
    DROP TABLE ticket_tiers;
    DROP TABLE events;
    DROP TABLE users;
    """)
