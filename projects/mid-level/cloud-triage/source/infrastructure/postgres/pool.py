from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector_async
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "migrations"


async def _configure(connection: psycopg.AsyncConnection) -> None:
    await register_vector_async(connection)
    # The pool requires the connection to be idle after configure.
    await connection.commit()


def create_pool(conninfo: str, max_size: int = 10) -> AsyncConnectionPool:
    return AsyncConnectionPool(
        conninfo,
        min_size=1,
        max_size=max_size,
        open=False,
        configure=_configure,
        kwargs={"row_factory": dict_row, "connect_timeout": 5},
        timeout=10,
    )


async def migrate(conninfo: str) -> list[str]:
    """Applies the SQL files in migrations/ that were not applied yet."""
    applied: list[str] = []
    async with await psycopg.AsyncConnection.connect(conninfo, autocommit=True) as connection:
        await connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        # Two containers starting together must not migrate at the same time.
        await connection.execute("SELECT pg_advisory_lock(hashtext('cloud-triage-migrate'))")
        try:
            rows = await (await connection.execute("SELECT name FROM schema_migrations")).fetchall()
            done = {row[0] for row in rows}
            for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
                if path.name in done:
                    continue
                async with connection.transaction():
                    await connection.execute(path.read_text(encoding="utf-8"))  # type: ignore[arg-type]
                    await connection.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,))
                applied.append(path.name)
        finally:
            await connection.execute("SELECT pg_advisory_unlock(hashtext('cloud-triage-migrate'))")
    return applied
