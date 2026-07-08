import os
from sqlalchemy import create_engine, Engine

try:
    # .env loading is a dev convenience; production (Vercel) uses real env vars
    # and installs runtime-only deps, so dotenv may be absent — that's fine.
    from dotenv import load_dotenv

    load_dotenv()
except ModuleNotFoundError:  # ponytail: dev-only, no runtime dep needed
    pass


def _normalize(url: str) -> str:
    # pgserver / Neon hand back a bare "postgresql://"; force the psycopg 3 driver.
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def get_engine() -> Engine:
    url = _normalize(os.environ["DATABASE_URL"])
    # pool_pre_ping avoids stale-connection errors against serverless poolers (Neon).
    return create_engine(url, pool_pre_ping=True, future=True)
