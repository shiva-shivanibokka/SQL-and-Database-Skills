## Deploy (free tier)
1. Create a Neon project → copy the **pooled** connection string.
2. `vercel link` this repo.
3. `vercel env add DATABASE_URL` → paste the Neon pooled URL
   (convert prefix to `postgresql+psycopg://`).
4. Run migrations against Neon once, locally:
   `DATABASE_URL=<neon-url> alembic upgrade head`
5. `vercel --prod`.
6. Verify: open `https://<app>.vercel.app/` (visualizer) and `/docs` (Swagger).

**Security note:** `POST /api/reset-demo` performs an unguarded `TRUNCATE` of all
tables — it exists only to reset the live concurrency demo. Before any non-demo
use, gate it behind an auth check or a `DEMO_MODE` env flag, or remove it.
