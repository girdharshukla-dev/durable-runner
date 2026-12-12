import asyncio
import sys
import importlib

from typing import Any
from uuid import UUID
from psycopg.types.json import Jsonb

from .db import connection, open_pool, pool_close
from .registry import get_workflow
from .context import Context


async def claim_run() -> dict[str, Any] | None:
    async with connection() as conn:
        current = await conn.execute(
            """
            UPDATE workflows SET status = 'running', updated_at = now()
            WHERE id = (
                SELECT id from workflows
                WHERE status IN ('pending', 'running')
                ORDER BY created_at
                LIMIT 1
            )
            RETURNING id, name, input
            """
        )
        return await current.fetchone()


async def execute_run(run: dict[str, Any]) -> None:
    workflow_id: UUID = run["id"]
    try:
        fn = get_workflow(run["name"])
        result = await fn(Context(workflow_id), **run["input"])
        await finish_run(workflow_id, "completed", result=result)
    except Exception as excep:
        await finish_run(workflow_id, "failed", error=f"{type(excep).__name__}:{excep}")


async def finish_run(
    workflow_id: UUID, status: str, *, result: Any = None, error: str | None = None
) -> None:
    async with connection() as conn:
        await conn.execute(
            """
            UPDATE workflows SET status = %s, result = %s, error = %s, updated_at = now()
            WHERE id = %s
            """,
            (
                status,
                Jsonb(result) if status == "completed" else None,
                error,
                workflow_id,
            ),
        )


async def worker_run() -> None:
    await open_pool()
    try:
        while True:
            run = await claim_run()
            if run is None:
                await asyncio.sleep(1)
            else:
                await execute_run(run)
    finally:
        await pool_close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m durable_runner.py <workflow module>")
    importlib.import_module(sys.argv[1])
    try:
        asyncio.run(worker_run())
    except KeyboardInterrupt:
        print("worker stopped")
