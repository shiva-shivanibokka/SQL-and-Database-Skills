"""Boot a local Postgres via pgserver (bundled Postgres 16, no Docker).

    python -m bookit.localdb        # prints a DATABASE_URL to export/put in .env
"""
import os
import pgserver


def start(data_dir: str = ".pgdata") -> str:
    os.makedirs(data_dir, exist_ok=True)
    server = pgserver.get_server(data_dir)
    return server.get_uri()  # postgresql://postgres:@127.0.0.1:PORT/postgres


if __name__ == "__main__":
    print("DATABASE_URL=" + start())
