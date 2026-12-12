import asyncio
import random
from uuid import UUID

from durable_runner.context import Context
from durable_runner.db import connection
from durable_runner.registry import workflow


# fake side effect
async def effect(run_id: UUID, step: str) -> str:
    await asyncio.sleep(random.uniform(0.02, 0.08))  # pretend to work
    async with connection() as conn:
        await conn.execute(
            "INSERT INTO chaos_effects (run_id, step) VALUES (%s, %s)",
            (run_id, step),
        )
    return step


@workflow
async def chaos_workflow(ctx: Context) -> str:
    await ctx.step("a", effect, ctx.workflow_id, "a")
    await ctx.step("b", effect, ctx.workflow_id, "b")
    await ctx.step("c", effect, ctx.workflow_id, "c")
    return "done"
