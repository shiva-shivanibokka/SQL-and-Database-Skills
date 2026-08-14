# SQL and Database Skills

Two things live in this repo: **BookIt**, a Postgres event-ticketing system
that demonstrates production database engineering, and a set of **SQL
notebooks** covering fundamentals through FAANG-level interview patterns on a
2.6M-row synthetic e-commerce database.

---

## BookIt — Production Database Engineering

A Postgres-backed event-ticketing system built to demonstrate schema design,
migrations, transactions/concurrency, indexing, and an analytics (dbt) layer
end to end — not a toy CRUD app. The centerpiece is a booking path that
provably cannot oversell the last seat under concurrent load, backed by a
row lock and a test that races two buyers against it.

Code lives under [`bookit/`](bookit/); the dbt analytics layer under
[`dbt/`](dbt/).

| Skill | Artifact |
|---|---|
| Data modeling | Schema (`bookit/migrations/versions/V001_initial_schema.py`) + [`docs/ERD.md`](docs/ERD.md) |
| Migrations | Alembic `V001` (initial schema), `V002` (index-only, no schema change) — [`bookit/migrations/versions/`](bookit/migrations/versions/) |
| Transactions / concurrency | `bookit/booking.py` — `book_safe`'s `SELECT ... FOR UPDATE` row lock, verified by the oversell tests in `tests/test_booking.py` |
| Indexing | [`docs/benchmarks.md`](docs/benchmarks.md) — real `EXPLAIN ANALYZE`, 83.7ms Seq Scan → 19.1ms Index Only Scan, 4.4x |
| Analytics engineering | dbt marts in [`dbt/models/marts/`](dbt/models/marts/) (staging → fact → marts, with dbt tests) |
| CI | GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) — Postgres service container, migrate, test on every push |

**The honest part:** `book_naive` is deliberately buggy — it reads
availability, then inserts, with no lock, so two concurrent buyers can both
read "1 seat left" and both win. `book_safe` fixes it with a row lock on the
ticket tier, taken before the availability check, so the second booker blocks
until the first commits and then correctly sees the seat is gone.
`tests/test_booking.py::test_safe_never_oversells` races two threads against
`book_safe` on a one-seat tier and asserts exactly one booking is confirmed —
the last seat is never oversold. The same repo also keeps
`test_naive_oversells_the_last_seat`, which asserts the *bug* reproduces, so
the fix has a documented failure mode to point at.

**Why that second test isn't flaky.** Asserting that a race condition *happens*
is normally a coin flip — if the scheduler runs one thread to completion first,
no race occurs and the test fails with nothing actually wrong. Both booking
functions therefore take a `race_delay` that sleeps between the read and the
write, and the tests pass `0.2`. That widens the read-to-write window until the
interleaving is guaranteed, so the bug reproduces deterministically instead of
usually. The delay defaults to `0.0`, so it costs production nothing.

The interactive visualizer at [`public/index.html`](public/index.html) runs this
race live in a browser — six tabs covering the race itself, the two SQL
statements side by side, the schema decisions, the indexing benchmark, and the
provenance of the data behind it.

Full write-up: [`docs/ERD.md`](docs/ERD.md) (schema rationale) and
[`docs/benchmarks.md`](docs/benchmarks.md) (indexing benchmark). Static
summary page: [`public/report.html`](public/report.html).

### Deploying

The API is a Vercel Python function; the visualizer is static. It needs a
Postgres — [Neon](https://neon.com)'s free plan fits, and requires no card.

```bash
vercel link
vercel env add DATABASE_URL     # Neon pooled URL, prefix postgresql+psycopg://
vercel env add DEMO_MODE        # set to 1 — see below
DATABASE_URL=<neon-url> alembic upgrade head
vercel --prod
```

**`DEMO_MODE` is required for the visualizer to work, and is deliberately not
the default.** `POST /api/reset-demo` TRUNCATEs every table with no
authentication so the race can be re-run from a known state. That is fine
against a throwaway demo database whose entire contents the endpoint recreates,
and catastrophic against anything else — so a deployment has to opt in rather
than inherit the behaviour. Without the flag the endpoint returns 403 and the
page says so.

**No keepalive on this one, on purpose.** Neon's free plan allows 100
compute-hours per month and suspends the database past that; compute scales to
zero after five minutes idle. Pinging it to stay warm would exhaust the
allowance in days. The cost is a sub-second wake on the first click.

### Run locally

No Docker required — the test suite auto-provisions a local Postgres via
`pgserver` (a pip-bundled Postgres 16 binary) the first time it runs.

```bash
pip install -r requirements-dev.txt

# optional: boot a local Postgres and print its DATABASE_URL yourself
python -m bookit.localdb

alembic upgrade head
python -m pytest

uvicorn bookit.api.index:app --reload
# open http://127.0.0.1:8000/docs for Swagger, http://127.0.0.1:8000/ for the visualizer
```

For a live deployed URL (Neon + Vercel, free tier), see
[`docs/deploy.md`](docs/deploy.md) — deploy it yourself to get a working link;
no fake demo URL is published here.

---

## SQL Notebooks

Production-grade SQL from fundamentals through FAANG-level interview patterns — demonstrated on a realistic 2.6M-row synthetic e-commerce database.

Every notebook is framed as a working analyst answering real business questions, not a tutorial explaining syntax. The SQL patterns covered here are directly drawn from publicly reported interview questions at Meta, Airbnb, Stripe, LinkedIn, Google, Amazon, and Uber.

---

## Database Schema

A synthetic e-commerce company: 3 years of data, 7 tables, 2.65M+ rows.

```
users           50,000 rows   — customers, signup date, channel, country, premium flag
products           500 rows   — name, category, price, cost, active flag
orders         200,000 rows   — status (completed/returned/cancelled), discount, total
order_items    385,661 rows   — line items linking orders to products
events       2,000,000 rows   — clickstream: page_view, add_to_cart, checkout, search
experiments     30,000 rows   — two A/B tests with planted signal (treatment wins)
support_tickets 15,000 rows   — category, priority, resolution time, CSAT score
```

Generate the database locally (one-time, ~90 seconds):

```bash
pip install -r requirements-notebooks.txt
python data/generate_data.py
# Output: data/ecommerce.db  (~300 MB)
```

---

## Notebooks

| # | Notebook | Topics | FAANG Pattern |
|---|---|---|---|
| 01 | [SQL Fundamentals](notebooks/01_sql_fundamentals.ipynb) | SELECT, WHERE, GROUP BY, HAVING, all JOIN types, NULL handling, date arithmetic, subqueries | Amazon, Uber everyday SQL |
| 02 | [Window Functions](notebooks/02_window_functions.ipynb) | ROW_NUMBER, RANK, DENSE_RANK, NTILE, LAG, LEAD, running totals, rolling averages, FIRST/LAST VALUE, percentile calculation without built-in functions | The #1 tested advanced SQL skill at every company |
| 03 | [Advanced Patterns](notebooks/03_advanced_sql_patterns.ipynb) | Anti-join (3 approaches + NULL trap), top-N per group, conditional aggregation, gap-and-island problems, sweep-line algorithm, self-joins, market basket | Tier-3 FAANG questions — gap-and-island (LinkedIn/Meta), sweep-line (Stripe) |
| 04 | [CTEs and Optimization](notebooks/04_ctes_optimization_and_query_design.ipynb) | Single and chained CTEs, recursive CTEs (date spine, integer series, org hierarchy), EXPLAIN QUERY PLAN, index performance benchmarks with real timing, 5 optimization patterns | Google optimization depth, dbt-style pipeline patterns |
| 05 | [SQL for Analytics](notebooks/05_sql_for_analytics.ipynb) | Cohort retention heatmap, funnel analysis (overall + device-segmented), sessionization from raw events, A/B test z-statistic in SQL with guardrail checks, point-in-time correct joins | The 4 questions asked in every DA/DS analytics round |

---

## Topics Covered

### Fundamentals (Notebook 01)
- `SELECT`, `WHERE`, `ORDER BY`, `LIMIT`, `DISTINCT`
- All aggregate functions: `SUM`, `COUNT`, `COUNT(DISTINCT)`, `AVG`, `MIN`, `MAX`
- `GROUP BY` + `HAVING` — filtering aggregates vs filtering rows
- `INNER JOIN`, `LEFT JOIN`, `RIGHT JOIN`, `FULL OUTER JOIN`, `CROSS JOIN`
- Anti-join pattern: users who never placed an order
- Multi-table joins with `GROUP_CONCAT`
- `NULL` handling: `IS NULL`, `COALESCE`, `NULLIF`, `COUNT(*)` vs `COUNT(col)` difference
- Date arithmetic: `DATE()`, `strftime()`, `julianday()`, relative dates, weekday extraction

### Window Functions (Notebook 02)
- `ROW_NUMBER()` — unique sequential rank within partition
- `RANK()` vs `DENSE_RANK()` — gap-skipping vs no-gap, side-by-side comparison
- `NTILE(n)` — bucket users into spend quartiles
- `LAG(col, offset, default)` / `LEAD()` — access previous/next row values for time-series
- Month-over-month revenue change using `LAG`
- 30-day loyal buyer detection using `LAG` on order dates
- `SUM() OVER (ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)` — cumulative totals
- 7-day rolling average: `AVG() OVER (ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)`
- `FIRST_VALUE`, `LAST_VALUE` — with correct frame clause (the common frame trap)
- Percentile calculation without `PERCENTILE_CONT` — the Google interview pattern

### Advanced Patterns (Notebook 03)
- **Anti-join**: `LEFT JOIN + IS NULL` vs `NOT EXISTS` vs `NOT IN` — performance and NULL trap comparison
- **Top-N per group**: `ROW_NUMBER() OVER (PARTITION BY ...)` — the correct approach vs wrong subquery approach
- **Nth-item selection**: user's 3rd order — the Uber interview pattern
- **Conditional aggregation**: `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` — pivot tables in SQL, the Airbnb "90/365/all-time" pattern
- **Gap-and-island**: consecutive order streak detection using date minus ROW_NUMBER trick
- **Sweep-line**: peak concurrent sessions using `UNION ALL` with +1/-1 deltas and running SUM — the Stripe-style hard question
- **Self-join**: market basket analysis (product co-occurrence), rapid-order fraud detection

### CTEs and Optimization (Notebook 04)
- Single CTE — nested subquery rewritten for readability
- Chained CTEs — 4-step customer health scorecard pipeline
- dbt-style naming: `stg_orders` → `int_order_metrics` → `fct_customer_summary`
- **Recursive CTEs**: date spine generation, integer sequence, org hierarchy traversal with breadcrumb path
- `EXPLAIN QUERY PLAN` — reading SCAN vs SEARCH output
- **Timed benchmarks**: 3 real before/after measurements with matplotlib bar chart showing speedup
- B-tree index types, covering indexes, partial indexes
- Filter pushdown, avoiding `SELECT *`, `EXISTS` vs `IN` vs `JOIN` performance, function-on-index-column antipattern

### SQL for Analytics (Notebook 05)
- **Cohort retention**: monthly acquisition cohorts → retention % triangle → seaborn annotated heatmap
- **Funnel analysis**: 5-step purchase funnel, overall + device-segmented, waterfall chart with drop-off rates
- **Sessionization**: 30-minute inactivity gap → session assignment using `LAG` + cumulative sum
- **A/B testing in SQL**: conversion rate, z-statistic computed entirely in SQL, guardrail metric check, structured ship/no-ship recommendation
- **Point-in-time correct joins**: temporal filter in `JOIN ON` clause to prevent label leakage — the ML feature engineering pattern

---

## Why These Patterns Matter

| Pattern | Where It Appears |
|---|---|
| Window functions | Every FAANG SQL screen |
| Gap-and-island | LinkedIn, Meta, Stripe hard rounds |
| Sweep-line (concurrent events) | Stripe, advanced ML platform roles |
| Anti-join (NOT IN NULL trap) | Meta, Amazon common filter questions |
| Cohort retention triangle | Airbnb, TikTok, Meta product analytics |
| A/B test in SQL | Meta, Airbnb, LinkedIn analytics rounds |
| Sessionization | Any company with clickstream data |
| Point-in-time joins | ML feature engineering, Feast equivalent |

---

## Stack

| Tool | Purpose |
|---|---|
| SQLite | Primary database (zero setup, runs anywhere) |
| `sqlite3` | Python standard library connector |
| `pandas` | Result display and post-processing |
| `matplotlib` / `seaborn` | Visualization (timing benchmarks, retention heatmap, funnel chart) |
| `Faker` | Synthetic data generation |

---

## Author

**Shivani Bokka**
