import asyncio
import random
import subprocess
import sys
import time
from uuid import UUID

import examples.chaos_test.chaos
from durable_runner.client import start_workflow
from durable_runner.db import pool_close, connection, open_pool

STEPS_PER_RUN = 3
TIMEOUT_SECONDS = 300


async def count_unfinished(run_ids: list[UUID] | None = None) -> int:
    query = "SELECT count(*) AS n FROM workflows WHERE status IN ('pending', 'running')"
    params: tuple[list[UUID], ...] = ()
    if run_ids is not None:
        query += " AND id = ANY(%s)"
        params = (run_ids,)
    async with connection() as conn:
        cur = await conn.execute(query, params)
        row = await cur.fetchone()
    if row is None:
        raise RuntimeError("count query returned no row")
    return row["n"]


async def main(num_runs: int) -> bool:
    await open_pool()
    try:
        # Leftover runs from other workflows would crash the chaos worker.
        leftover = await count_unfinished()
        if leftover:
            print(
                f"{leftover} unfinished runs already in the database; clear them first:"
            )
            print("  DELETE FROM workflows WHERE status IN ('pending', 'running');")
            return False

        async with connection() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chaos_effects (
                    run_id UUID NOT NULL,
                    step TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )
            await conn.execute("TRUNCATE chaos_effects")

        run_ids = [await start_workflow("chaos_workflow") for _ in range(num_runs)]
        print(
            f"started {num_runs} runs; killing the worker at random until all finish..."
        )

        kills = 0
        deadline = time.monotonic() + TIMEOUT_SECONDS
        while await count_unfinished(run_ids) > 0:
            if time.monotonic() > deadline:
                print(f"timed out after {TIMEOUT_SECONDS}s")
                return False
            worker = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "durable_runner.worker",
                    "examples.chaos_test.chaos",
                ],
                stdout=subprocess.DEVNULL,
            )
            await asyncio.sleep(random.uniform(1.0, 3.0))
            worker.kill()  # SIGKILL: no cleanup, no goodbye
            worker.wait()
            kills += 1

        async with connection() as conn:
            cur = await conn.execute(
                "SELECT status, count(*) AS n FROM workflows WHERE id = ANY(%s) GROUP BY status",
                (run_ids,),
            )
            by_status = {r["status"]: r["n"] for r in await cur.fetchall()}
            cur = await conn.execute(
                """
                SELECT count(*) AS total, count(DISTINCT (run_id, step)) AS distinct_effects
                FROM chaos_effects
                """
            )
            effects = await cur.fetchone()
        if effects is None:
            raise RuntimeError("effects query returned no row")

        expected = num_runs * STEPS_PER_RUN
        completed = by_status.get("completed", 0)
        failed = by_status.get("failed", 0)
        total, distinct = effects["total"], effects["distinct_effects"]
        missing = expected - distinct
        duplicates = total - distinct

        print(f"runs:         {num_runs} (completed {completed}, failed {failed})")
        print(f"worker kills: {kills}")
        print(
            f"side effects: expected {expected}, distinct {distinct}, total rows {total}"
        )
        print(f"missing:      {missing}")
        print(
            f"duplicates:   {duplicates}  (a kill landed between a step's effect and its save)"
        )

        ok = completed == num_runs and missing == 0
        print("PASS" if ok else "FAIL")
        return ok
    finally:
        await pool_close()


if __name__ == "__main__":
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    sys.exit(0 if asyncio.run(main(runs)) else 1)
