# example workflow - fetch a page, summarize it, email the summary.

import asyncio

from durable_runner.context import Context
from durable_runner.registry import workflow


async def fetch_page(url: str) -> str:
    await asyncio.sleep(3)
    print(f"  [fetch] fetched {url}")
    return f"<contents of {url}>"


async def summarize(text: str) -> str:
    await asyncio.sleep(3)
    print("  [summarize] called the LLM")
    return f"summary of {text}"


async def send_email(to: str, body: str) -> str:
    await asyncio.sleep(3)
    print(f"  [email] SENT to {to}: {body}")
    return "sent"


@workflow
async def summarize_article(ctx: Context, url: str, email: str) -> str:
    page = await ctx.step("fetch", fetch_page, url)
    summary = await ctx.step("summarize", summarize, page)
    await ctx.step("email", send_email, email, summary)
    return summary
