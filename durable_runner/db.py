import os

from psycopg.rows import dict_row, DictRow
from psycopg_pool import AsyncConnectionPool
from psycopg import AsyncConnection

from contextlib import AbstractAsyncContextManager

DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL not set")

pool = AsyncConnectionPool(
    DATABASE_URL,
    connection_class=AsyncConnection[DictRow],
    open=False,
    kwargs={"row_factory": dict_row},
)


async def open_pool() -> None:
    await pool.open(wait=True)


async def pool_close() -> None:
    await pool.close()


def connection() -> AbstractAsyncContextManager[AsyncConnection[DictRow]]:
    return pool.connection()
