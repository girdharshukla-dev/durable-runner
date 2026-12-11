from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from .db import connection
from .registry import get_workflow


async def start_workflow(name: str, inputs: dict[str, Any] | None = None) -> UUID:
    get_workflow(name)
    async with connection() as conn:
        current = await conn.execute(
            "INSERT INTO workflows (name, input) VALUES (%s, %s) RETURNING id",
            (name, Jsonb(inputs or {})),
        )
        row = await current.fetchone()

    if row is None:
        raise RuntimeError("insert into workflows returned no row")

    return row["id"]
