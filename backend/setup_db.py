"""Create the trading_bot database if it doesn't exist.
Run once before migrations: python setup_db.py
"""

import asyncio
import asyncpg
from app.config import settings


def _parse_url(url: str) -> dict:
    """Extract host, port, user, password, dbname from an asyncpg-style URL."""
    # postgresql+asyncpg://user:pass@host:port/dbname
    clean = url.replace("postgresql+asyncpg://", "").replace("postgresql://", "")
    userpass, hostdb = clean.split("@", 1)
    user, password = userpass.split(":", 1)
    hostport, dbname = hostdb.split("/", 1)
    if ":" in hostport:
        host, port = hostport.split(":", 1)
    else:
        host, port = hostport, "5432"
    return {
        "user": user,
        "password": password,
        "host": host,
        "port": int(port),
        "database": dbname,
    }


async def main():
    params = _parse_url(settings.database_url)
    target_db = params.pop("database")

    # Connect to default 'postgres' db to run CREATE DATABASE
    conn = await asyncpg.connect(**params, database="postgres")
    try:
        exists = await conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", target_db
        )
        if exists:
            print(f'Database "{target_db}" already exists.')
        else:
            await conn.execute(f'CREATE DATABASE "{target_db}"')
            print(f'Database "{target_db}" created successfully.')
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
