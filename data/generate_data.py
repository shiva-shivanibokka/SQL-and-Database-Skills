"""
generate_data.py
================
Generates a realistic synthetic e-commerce SQLite database for all SQL notebooks.

Schema
------
users          — 50,000 registered customers
products       — 500 products across 8 categories
orders         — ~200,000 orders over 3 years
order_items    — ~500,000 line items
events         — ~2,000,000 clickstream events (page views, add-to-cart, etc.)
experiments    — A/B test assignments for 30,000 users
support_tickets— 15,000 customer support tickets

Run
---
    python data/generate_data.py

Output: data/ecommerce.db  (SQLite, ~120 MB)
Estimated runtime: ~60-90 seconds
"""

import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from faker import Faker

SEED = 42
random.seed(SEED)
np.random.seed(SEED)
fake = Faker()
Faker.seed(SEED)

DB_PATH = Path(__file__).parent / "ecommerce.db"

# ── Constants ──────────────────────────────────────────────────────────────────
N_USERS = 50_000
N_PRODUCTS = 500
N_ORDERS = 200_000
N_EVENTS = 2_000_000
N_TICKETS = 15_000
N_AB_USERS = 30_000

START_DATE = datetime(2022, 1, 1)
END_DATE = datetime(2024, 12, 31)

CATEGORIES = {
    "Electronics": (49.99, 999.99),
    "Clothing": (9.99, 149.99),
    "Home & Garden": (14.99, 299.99),
    "Sports": (19.99, 399.99),
    "Books": (4.99, 49.99),
    "Beauty": (8.99, 89.99),
    "Toys": (9.99, 129.99),
    "Food": (2.99, 39.99),
}

CHANNELS = ["organic_search", "paid_search", "social", "email", "direct", "referral"]
COUNTRIES = (
    ["US"] * 60
    + ["CA"] * 10
    + ["GB"] * 10
    + ["AU"] * 5
    + ["DE"] * 5
    + ["FR"] * 5
    + ["Other"] * 5
)
EVENT_TYPES = [
    "page_view",
    "product_view",
    "add_to_cart",
    "remove_from_cart",
    "checkout_start",
    "checkout_complete",
    "search",
    "wishlist_add",
]
EVENT_WEIGHTS = [0.40, 0.25, 0.12, 0.03, 0.06, 0.04, 0.07, 0.03]


def random_date(start: datetime, end: datetime) -> datetime:
    delta = end - start
    return start + timedelta(seconds=random.randint(0, int(delta.total_seconds())))


def create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    PRAGMA journal_mode = WAL;
    PRAGMA synchronous = NORMAL;

    DROP TABLE IF EXISTS support_tickets;
    DROP TABLE IF EXISTS experiments;
    DROP TABLE IF EXISTS events;
    DROP TABLE IF EXISTS order_items;
    DROP TABLE IF EXISTS orders;
    DROP TABLE IF EXISTS products;
    DROP TABLE IF EXISTS users;

    CREATE TABLE users (
        user_id         INTEGER PRIMARY KEY,
        email           TEXT    NOT NULL UNIQUE,
        first_name      TEXT    NOT NULL,
        last_name       TEXT    NOT NULL,
        country         TEXT    NOT NULL,
        acquisition_channel TEXT NOT NULL,
        signup_date     TEXT    NOT NULL,   -- ISO 8601
        is_premium      INTEGER NOT NULL DEFAULT 0,
        age_group       TEXT    NOT NULL    -- '18-24','25-34','35-44','45-54','55+'
    );

    CREATE TABLE products (
        product_id      INTEGER PRIMARY KEY,
        name            TEXT    NOT NULL,
        category        TEXT    NOT NULL,
        price           REAL    NOT NULL,
        cost            REAL    NOT NULL,
        is_active       INTEGER NOT NULL DEFAULT 1
    );

    CREATE TABLE orders (
        order_id        INTEGER PRIMARY KEY,
        user_id         INTEGER NOT NULL REFERENCES users(user_id),
        order_date      TEXT    NOT NULL,
        status          TEXT    NOT NULL,   -- 'completed','returned','cancelled'
        shipping_country TEXT   NOT NULL,
        discount_pct    REAL    NOT NULL DEFAULT 0.0,
        total_amount    REAL    NOT NULL
    );

    CREATE TABLE order_items (
        item_id         INTEGER PRIMARY KEY,
        order_id        INTEGER NOT NULL REFERENCES orders(order_id),
        product_id      INTEGER NOT NULL REFERENCES products(product_id),
        quantity        INTEGER NOT NULL,
        unit_price      REAL    NOT NULL
    );

    CREATE TABLE events (
        event_id        INTEGER PRIMARY KEY,
        user_id         INTEGER REFERENCES users(user_id),   -- NULL = anonymous
        session_id      TEXT    NOT NULL,
        event_type      TEXT    NOT NULL,
        product_id      INTEGER REFERENCES products(product_id),
        page_url        TEXT,
        event_ts        TEXT    NOT NULL,
        device_type     TEXT    NOT NULL   -- 'desktop','mobile','tablet'
    );

    CREATE TABLE experiments (
        assignment_id   INTEGER PRIMARY KEY,
        experiment_name TEXT    NOT NULL,
        user_id         INTEGER NOT NULL REFERENCES users(user_id),
        variant         TEXT    NOT NULL,  -- 'control','treatment'
        assigned_at     TEXT    NOT NULL,
        converted       INTEGER NOT NULL DEFAULT 0,
        converted_at    TEXT,
        revenue         REAL    NOT NULL DEFAULT 0.0
    );

    CREATE TABLE support_tickets (
        ticket_id       INTEGER PRIMARY KEY,
        user_id         INTEGER NOT NULL REFERENCES users(user_id),
        created_at      TEXT    NOT NULL,
        resolved_at     TEXT,
        category        TEXT    NOT NULL,  -- 'shipping','billing','product','other'
        priority        TEXT    NOT NULL,  -- 'low','medium','high'
        resolved        INTEGER NOT NULL DEFAULT 0,
        csat_score      INTEGER            -- 1-5, NULL if not rated
    );
    """)


def insert_users(conn: sqlite3.Connection) -> list[dict]:
    age_groups = ["18-24", "25-34", "35-44", "45-54", "55+"]
    age_weights = [0.15, 0.30, 0.25, 0.18, 0.12]
    users = []
    for uid in range(1, N_USERS + 1):
        signup = random_date(START_DATE, END_DATE)
        users.append(
            {
                "user_id": uid,
                "email": fake.unique.email(),
                "first_name": fake.first_name(),
                "last_name": fake.last_name(),
                "country": random.choice(COUNTRIES),
                "acquisition_channel": random.choice(CHANNELS),
                "signup_date": signup.isoformat(),
                "is_premium": 1 if random.random() < 0.15 else 0,
                "age_group": random.choices(age_groups, weights=age_weights)[0],
            }
        )
    conn.executemany(
        "INSERT INTO users VALUES(:user_id,:email,:first_name,:last_name,"
        ":country,:acquisition_channel,:signup_date,:is_premium,:age_group)",
        users,
    )
    print(f"  [OK] {N_USERS:,} users inserted")
    return users


def insert_products(conn: sqlite3.Connection) -> list[dict]:
    products = []
    cats = list(CATEGORIES.keys())
    for pid in range(1, N_PRODUCTS + 1):
        cat = random.choice(cats)
        lo, hi = CATEGORIES[cat]
        price = round(random.uniform(lo, hi), 2)
        products.append(
            {
                "product_id": pid,
                "name": f"{fake.word().capitalize()} {cat.split()[0]} {fake.word().capitalize()}",
                "category": cat,
                "price": price,
                "cost": round(price * random.uniform(0.35, 0.65), 2),
                "is_active": 1 if random.random() < 0.92 else 0,
            }
        )
    conn.executemany(
        "INSERT INTO products VALUES(:product_id,:name,:category,:price,:cost,:is_active)",
        products,
    )
    print(f"  [OK] {N_PRODUCTS:,} products inserted")
    return products


def insert_orders_and_items(
    conn: sqlite3.Connection, users: list[dict], products: list[dict]
) -> None:
    statuses = [
        "completed",
        "completed",
        "completed",
        "completed",
        "returned",
        "cancelled",
    ]
    orders_batch = []
    items_batch = []
    item_id = 1
    user_ids = [u["user_id"] for u in users]
    product_ids = [p["product_id"] for p in products]
    product_map = {p["product_id"]: p for p in products}

    for oid in range(1, N_ORDERS + 1):
        uid = random.choice(user_ids)
        # Orders cluster after signup — pick a user and order after their signup
        user = users[uid - 1]
        signup_dt = datetime.fromisoformat(user["signup_date"])
        latest = min(signup_dt + timedelta(days=random.randint(0, 900)), END_DATE)
        if latest <= signup_dt:
            latest = signup_dt + timedelta(days=1)
        odate = random_date(signup_dt, latest)
        status = random.choice(statuses)
        disc = round(random.choice([0, 0, 0, 0.05, 0.10, 0.15, 0.20]), 2)

        n_items = random.choices([1, 2, 3, 4, 5], weights=[50, 25, 12, 8, 5])[0]
        picked = random.sample(product_ids, k=min(n_items, N_PRODUCTS))
        subtotal = 0.0
        for prod_id in picked:
            qty = random.randint(1, 3)
            price = product_map[prod_id]["price"]
            items_batch.append(
                {
                    "item_id": item_id,
                    "order_id": oid,
                    "product_id": prod_id,
                    "quantity": qty,
                    "unit_price": price,
                }
            )
            subtotal += qty * price
            item_id += 1

        total = round(subtotal * (1 - disc), 2)
        orders_batch.append(
            {
                "order_id": oid,
                "user_id": uid,
                "order_date": odate.isoformat(),
                "status": status,
                "shipping_country": user["country"],
                "discount_pct": disc,
                "total_amount": total,
            }
        )

        if oid % 20_000 == 0:
            conn.executemany(
                "INSERT INTO orders VALUES(:order_id,:user_id,:order_date,"
                ":status,:shipping_country,:discount_pct,:total_amount)",
                orders_batch,
            )
            conn.executemany(
                "INSERT INTO order_items VALUES(:item_id,:order_id,:product_id,"
                ":quantity,:unit_price)",
                items_batch,
            )
            orders_batch.clear()
            items_batch.clear()
            print(f"    orders progress: {oid:,}/{N_ORDERS:,}")

    if orders_batch:
        conn.executemany(
            "INSERT INTO orders VALUES(:order_id,:user_id,:order_date,"
            ":status,:shipping_country,:discount_pct,:total_amount)",
            orders_batch,
        )
    if items_batch:
        conn.executemany(
            "INSERT INTO order_items VALUES(:item_id,:order_id,:product_id,"
            ":quantity,:unit_price)",
            items_batch,
        )
    print(f"  [OK] {N_ORDERS:,} orders and ~{item_id - 1:,} order_items inserted")


def insert_events(
    conn: sqlite3.Connection, users: list[dict], products: list[dict]
) -> None:
    devices = ["desktop", "mobile", "tablet"]
    device_w = [0.45, 0.48, 0.07]
    product_ids = [p["product_id"] for p in products]
    user_ids = [u["user_id"] for u in users]
    batch = []

    for eid in range(1, N_EVENTS + 1):
        etype = random.choices(EVENT_TYPES, weights=EVENT_WEIGHTS)[0]
        uid = random.choice(user_ids) if random.random() < 0.70 else None
        prod_id = (
            random.choice(product_ids)
            if etype
            in (
                "product_view",
                "add_to_cart",
                "remove_from_cart",
                "checkout_complete",
                "wishlist_add",
            )
            else None
        )
        ts = random_date(START_DATE, END_DATE)
        batch.append(
            {
                "event_id": eid,
                "user_id": uid,
                "session_id": fake.uuid4()[:8],
                "event_type": etype,
                "product_id": prod_id,
                "page_url": f"/{etype.replace('_', '-')}",
                "event_ts": ts.isoformat(),
                "device_type": random.choices(devices, weights=device_w)[0],
            }
        )
        if eid % 200_000 == 0:
            conn.executemany(
                "INSERT INTO events VALUES(:event_id,:user_id,:session_id,"
                ":event_type,:product_id,:page_url,:event_ts,:device_type)",
                batch,
            )
            batch.clear()
            print(f"    events progress: {eid:,}/{N_EVENTS:,}")

    if batch:
        conn.executemany(
            "INSERT INTO events VALUES(:event_id,:user_id,:session_id,"
            ":event_type,:product_id,:page_url,:event_ts,:device_type)",
            batch,
        )
    print(f"  [OK] {N_EVENTS:,} events inserted")


def insert_experiments(conn: sqlite3.Connection, users: list[dict]) -> None:
    """
    Two A/B experiments:
      checkout_redesign  — started 2023-06-01, tests new checkout flow
      email_discount     — started 2023-09-01, tests 10% discount email
    Treatment converts at a higher rate than control (planted signal).
    """
    exp_start = {
        "checkout_redesign": datetime(2023, 6, 1),
        "email_discount": datetime(2023, 9, 1),
    }
    conv_rates = {
        ("checkout_redesign", "control"): 0.032,
        ("checkout_redesign", "treatment"): 0.041,  # +28% lift
        ("email_discount", "control"): 0.018,
        ("email_discount", "treatment"): 0.027,  # +50% lift
    }
    aov = {
        ("checkout_redesign", "control"): 72.0,
        ("checkout_redesign", "treatment"): 74.5,
        ("email_discount", "control"): 68.0,
        ("email_discount", "treatment"): 63.0,  # guardrail: lower AOV with discount
    }

    sample = random.sample(users, N_AB_USERS)
    rows = []
    aid = 1
    for exp_name, start_dt in exp_start.items():
        exp_users = (
            sample[: N_AB_USERS // 2]
            if exp_name == "checkout_redesign"
            else sample[N_AB_USERS // 2 :]
        )
        for u in exp_users:
            variant = random.choice(["control", "treatment"])
            assigned = random_date(start_dt, start_dt + timedelta(days=60))
            cr = conv_rates[(exp_name, variant)]
            converted = 1 if random.random() < cr else 0
            conv_ts = (
                (assigned + timedelta(hours=random.randint(1, 72))).isoformat()
                if converted
                else None
            )
            revenue = (
                round(aov[(exp_name, variant)] * random.uniform(0.7, 1.3), 2)
                if converted
                else 0.0
            )
            rows.append(
                {
                    "assignment_id": aid,
                    "experiment_name": exp_name,
                    "user_id": u["user_id"],
                    "variant": variant,
                    "assigned_at": assigned.isoformat(),
                    "converted": converted,
                    "converted_at": conv_ts,
                    "revenue": revenue,
                }
            )
            aid += 1

    conn.executemany(
        "INSERT INTO experiments VALUES(:assignment_id,:experiment_name,:user_id,"
        ":variant,:assigned_at,:converted,:converted_at,:revenue)",
        rows,
    )
    print(f"  [OK] {len(rows):,} experiment assignments inserted")


def insert_support_tickets(conn: sqlite3.Connection, users: list[dict]) -> None:
    cats = ["shipping", "billing", "product", "other"]
    cat_w = [0.40, 0.25, 0.25, 0.10]
    priorities = ["low", "medium", "high"]
    pri_w = [0.50, 0.35, 0.15]
    rows = []
    for tid in range(1, N_TICKETS + 1):
        u = random.choice(users)
        created = random_date(START_DATE, END_DATE)
        resolved = 1 if random.random() < 0.82 else 0
        res_ts = (
            (created + timedelta(hours=random.randint(2, 96))).isoformat()
            if resolved
            else None
        )
        csat = random.randint(1, 5) if resolved and random.random() < 0.60 else None
        rows.append(
            {
                "ticket_id": tid,
                "user_id": u["user_id"],
                "created_at": created.isoformat(),
                "resolved_at": res_ts,
                "category": random.choices(cats, weights=cat_w)[0],
                "priority": random.choices(priorities, weights=pri_w)[0],
                "resolved": resolved,
                "csat_score": csat,
            }
        )
    conn.executemany(
        "INSERT INTO support_tickets VALUES(:ticket_id,:user_id,:created_at,"
        ":resolved_at,:category,:priority,:resolved,:csat_score)",
        rows,
    )
    print(f"  [OK] {N_TICKETS:,} support tickets inserted")


def create_indexes(conn: sqlite3.Connection) -> None:
    """Create indexes used in Notebook 04's EXPLAIN ANALYZE demonstrations."""
    conn.executescript("""
    CREATE INDEX IF NOT EXISTS idx_orders_user_id    ON orders(user_id);
    CREATE INDEX IF NOT EXISTS idx_orders_date       ON orders(order_date);
    CREATE INDEX IF NOT EXISTS idx_items_order_id    ON order_items(order_id);
    CREATE INDEX IF NOT EXISTS idx_events_user_id    ON events(user_id);
    CREATE INDEX IF NOT EXISTS idx_events_ts         ON events(event_ts);
    CREATE INDEX IF NOT EXISTS idx_events_type       ON events(event_type);
    CREATE INDEX IF NOT EXISTS idx_exp_name_variant  ON experiments(experiment_name, variant);
    """)
    print("  [OK] indexes created")


def main() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
        print(f"Removed existing {DB_PATH.name}")

    print(f"Generating {DB_PATH.name} ...")
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")

    print("Creating schema ...")
    create_schema(conn)

    print("Inserting users ...")
    users = insert_users(conn)
    conn.commit()

    print("Inserting products ...")
    products = insert_products(conn)
    conn.commit()

    print("Inserting orders + order_items ...")
    insert_orders_and_items(conn, users, products)
    conn.commit()

    print("Inserting events ...")
    insert_events(conn, users, products)
    conn.commit()

    print("Inserting experiments ...")
    insert_experiments(conn, users)
    conn.commit()

    print("Inserting support tickets ...")
    insert_support_tickets(conn, users)
    conn.commit()

    print("Creating indexes ...")
    create_indexes(conn)
    conn.commit()

    size_mb = DB_PATH.stat().st_size / 1024 / 1024
    print(f"\nDone! {DB_PATH.name} created ({size_mb:.1f} MB)")

    # Quick sanity check
    for tbl in [
        "users",
        "products",
        "orders",
        "order_items",
        "events",
        "experiments",
        "support_tickets",
    ]:
        n = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        print(f"  {tbl:<20} {n:>10,} rows")

    conn.close()


if __name__ == "__main__":
    main()
