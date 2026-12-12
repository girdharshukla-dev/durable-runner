import asyncio

import examples.summarize
from durable_runner.client import start_workflow
from durable_runner.db import pool_close, open_pool


async def main() -> None:
    await open_pool()
    try:
        run_id = await start_workflow(
            "summarize_article",
            {"url": "https://example.com/article", "email": "me@example.com"},
        )
        print(f"started run {run_id}")
    finally:
        await pool_close()


asyncio.run(main())
