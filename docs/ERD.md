# Schema & Design Rationale

```mermaid
erDiagram
    users ||--o{ bookings : places
    events ||--o{ ticket_tiers : has
    ticket_tiers ||--o{ bookings : sells

    users {
        bigint id PK
        text email UK
        timestamptz created_at
    }
    events {
        bigint id PK
        text name
        text venue
        timestamptz starts_at
    }
    ticket_tiers {
        bigint id PK
        bigint event_id FK
        text name
        integer price_cents
        integer total_quantity
    }
    bookings {
        bigint id PK
        bigint user_id FK
        bigint ticket_tier_id FK
        integer quantity
        text status
        timestamptz created_at
    }
```

Four tables, defined in `bookit/migrations/versions/V001_initial_schema.py`:
`users`, `events`, `ticket_tiers` (priced inventory for an event), and
`bookings` (a purchase against a tier). `V002` adds one index —
`idx_bookings_created_at` — with no schema change; see
[`docs/benchmarks.md`](benchmarks.md).

## Why this shape

- **Money as `price_cents INTEGER`** — exact, no float rounding on totals.
  A ticket price is a count of cents, not a fraction of a dollar; storing it
  as an integer means addition and comparison are exact at every layer
  (Postgres, Python, dbt) instead of accumulating float error.

- **Availability is derived, not stored.** There is no `seats_remaining`
  counter column on `ticket_tiers`. Availability is computed on read:

  ```sql
  SELECT total_quantity - COALESCE(SUM(quantity), 0)
  FROM ticket_tiers t
  LEFT JOIN bookings b ON b.ticket_tier_id = t.id AND b.status = 'confirmed'
  WHERE t.id = :tier_id
  ```

  (see `bookit/booking.py::available`). A mutable counter is a second copy
  of the truth that the booking rows already encode — it can drift out of
  sync with the actual confirmed bookings (a missed decrement, a bug in a
  cancel path, a partial migration). Deriving it from `bookings` means
  there is exactly one source of truth: the row set itself.

- **`CHECK` constraints push invariants into the database.**
  `price_cents >= 0`, `total_quantity >= 0`, `quantity > 0`, and
  `status IN ('confirmed','cancelled')` are enforced by Postgres, not by
  application code that every call site has to remember to re-check. An
  invalid row is rejected at the `INSERT`, regardless of which code path
  produced it.

- **The row lock is the correctness boundary, not a suggestion.**
  `SELECT id FROM ticket_tiers WHERE id = :tier_id FOR UPDATE` in
  `bookit/booking.py::book_safe` takes a row lock on the tier being booked
  before re-reading availability. A second concurrent booker blocks on that
  `SELECT ... FOR UPDATE` until the first transaction commits, then reads
  availability *after* the first booking is visible — so it correctly sees
  the seat is gone instead of racing on a stale read. `book_naive` in the
  same file omits the lock on purpose (read availability, then insert, no
  serialization) to demonstrate the failure mode it fixes: two concurrent
  callers both read "1 seat available" and both insert, overselling the
  last seat. `tests/test_booking.py` asserts both behaviors directly —
  `test_naive_oversells_the_last_seat` and `test_safe_never_oversells`.
