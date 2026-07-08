# BookIt — Query Optimization Benchmark

Measured, not simulated. `bookit/seed.py` bulk-seeded the local Postgres
(pgserver) instance via `generate_series`:

- `users`: 50,000
- `events`: 200
- `ticket_tiers`: 1,000
- `bookings`: 1,000,000 (confirmed via `SELECT count(*) FROM bookings;`)

`bookings.created_at` is randomly distributed over the last 365 days
(`now() - (random()*365 days)`), so a 30-day window matches roughly
81,000 of the 1,000,000 rows (~8%) — selective enough to be a realistic
"recent activity" dashboard query, not a full-table query.

Query under test:

```sql
EXPLAIN ANALYZE
SELECT date_trunc('day', created_at) d, count(*)
FROM bookings
WHERE created_at >= now() - interval '30 days'
GROUP BY 1 ORDER BY 1;
```

## Before (no index on `bookings.created_at`)

```
Finalize GroupAggregate  (cost=16976.25..17027.42 rows=200 width=16) (actual time=74.960..83.661 rows=30 loops=1)
  Group Key: (date_trunc('day'::text, created_at))
  ->  Gather Merge  (cost=16976.25..17022.92 rows=400 width=16) (actual time=74.949..83.642 rows=90 loops=1)
        Workers Planned: 2
        Workers Launched: 2
        ->  Sort  (cost=15976.23..15976.73 rows=200 width=16) (actual time=58.358..58.360 rows=30 loops=3)
              Sort Key: (date_trunc('day'::text, created_at))
              Sort Method: quicksort  Memory: 26kB
              Worker 0:  Sort Method: quicksort  Memory: 26kB
              Worker 1:  Sort Method: quicksort  Memory: 26kB
              ->  Partial HashAggregate  (cost=15966.09..15968.59 rows=200 width=16) (actual time=58.228..58.233 rows=30 loops=3)
                    Group Key: date_trunc('day'::text, created_at)
                    Batches: 1  Memory Usage: 40kB
                    Worker 0:  Batches: 1  Memory Usage: 40kB
                    Worker 1:  Batches: 1  Memory Usage: 40kB
                    ->  Parallel Seq Scan on bookings  (cost=0.00..15414.41 rows=110335 width=8) (actual time=0.025..55.441 rows=27031 loops=3)
                          Filter: (created_at >= (now() - '30 days'::interval))
                          Rows Removed by Filter: 306303
Planning Time: 0.372 ms
Execution Time: 83.735 ms
```

`Parallel Seq Scan on bookings`, as expected with no supporting index —
Postgres reads all 1,000,000 rows (split across 2 parallel workers) and
throws away the ~919,000 that don't match the filter.

## Migration V002

`bookit/migrations/versions/V002_add_bookings_created_at_index.py`:

```python
def upgrade():
    op.execute("CREATE INDEX idx_bookings_created_at ON bookings(created_at)")
```

Applied with `alembic upgrade head` (`alembic current` → `V002 (head)`).

## After (`idx_bookings_created_at` present)

```
Sort  (cost=2404.64..2405.55 rows=366 width=16) (actual time=19.056..19.058 rows=30 loops=1)
  Sort Key: (date_trunc('day'::text, created_at))
  Sort Method: quicksort  Memory: 26kB
  ->  HashAggregate  (cost=2384.48..2389.05 rows=366 width=16) (actual time=19.007..19.011 rows=30 loops=1)
        Group Key: date_trunc('day'::text, created_at)
        Batches: 1  Memory Usage: 37kB
        ->  Index Only Scan using idx_bookings_created_at on bookings  (cost=0.43..1966.07 rows=83682 width=8) (actual time=0.197..12.586 rows=81092 loops=1)
              Index Cond: (created_at >= (now() - '30 days'::interval))
              Heap Fetches: 0
Planning Time: 0.773 ms
Execution Time: 19.104 ms
```

The planner switched to an `Index Only Scan using idx_bookings_created_at`
(no seq scan, no parallel workers needed) — it visits only the ~81,000
matching index entries instead of all 1,000,000 heap rows, and satisfies
the query straight from the index (`Heap Fetches: 0`).

## Speedup

**83.735 ms → 19.104 ms — a 4.4x reduction in execution time** on the
same 1,000,000-row `bookings` table, same query, same data.

No predicate adjustment was needed: the planner genuinely preferred the
new index at the original 30-day window (~8% of rows), so both plans
above are the real, unmodified `EXPLAIN ANALYZE` output from the same
seeded database.
